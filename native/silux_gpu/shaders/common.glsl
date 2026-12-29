// What the programs that draw shapes share.
#extension GL_EXT_control_flow_attributes : require

#include "frame.glsl"

#ifdef LOOKS_ROUND
// What draws nothing is told of no shape.
struct Shape {
#else
layout(push_constant, scalar) uniform Shape {
#endif
    uint sheet;
    uint maps;      // which of the four are there
    uint kind;      // 0 has a sheet, 1 carries it in its corners, 2 is glass
    uint flags;     // 1 its corners carry its light, 2 a valve, 4 its inside, 8 mica, 16 smoked, 32 a pane, 64 a lit pilot,
                    // 128 the room's, 256 drawn after the lens's blur, 512 printed and worn, 1024 the museum's,
                    // 2048 it turns, 4096 it gives light, 8192 water, 16384 with one of `finishes`,
                    // 32768 it splits the light (`maps`: 1 a disc, 2 a wafer, 3 one of its dies; `turn`: its
                    // middle and which way its X and Y go), 65536 a piece in its case, 131072 hands and dust have
                    // left their mark on it, 262144 velvet, 2097152 the museum's, but with a sheet: see `slip.rs`,
                    // 4194304 a thread of water that falls: see `ending.rs`, 8388608 the text of a case, that
                    // isn't seen in its glass, 16777216 a splinter of a pane, 33554432 paper: light goes through it,
                    // 67108864 sparks that cool as they get smaller, 134217728 the cracks of a pane,
                    // 268435456 the wool of a uniform, 536870912 the marble of the fountain,
                    // 1073741824 the paper of the teletype (`turn`: its lower left corner and its two ways)
    vec2 silver;    // between which heights a valve's mirror starts; in other glass, how cloudy it is; in the
                    // museum, how much what is switched on in its room is and, over nought, that it is the S as
                    // `frame.heart` has it
    mat3 turn;      // from the way its normals are painted to the scene; in a valve, by rows: how wide it is, where
                    // it stands and how tall it is, and the light of its mica in the middle and at the rim; with a
                    // finish, how many to a metre, how deep its bumps are and how dirty it gets, what makes the
                    // middle of the sheet one, and whether its grain goes up; in threads of water, how many
                    // strands there are and how thick
    mat4 through;   // for `near.vert`, what it is seen through; for the rest, how what turns has turned
} shape;

// How much is left of the light of the lamps where the switchboard has blown.
float fed(vec3 at) {
    float there = smoothstep(frame.dark.x, frame.dark.y, at.x) * step(frame.dark.z, at.y);
    return frame.dark.y > frame.dark.x ? mix(1.0, frame.dark.w, there) : 1.0;
}

// And of what a shelf of the great machine gives, once its valves have blown.
float shelved(vec3 at) {
    if (frame.shelf[0].w >= 1.0) return 1.0;
    vec3 within = smoothstep(vec3(-0.03), vec3(0.03), min(at - frame.shelf[0].xyz, frame.shelf[1].xyz - at));
    return mix(1.0, frame.shelf[0].w, within.x * within.y * within.z);
}

// And how much with a cloud over the moon: `moonlit`, which part of it is what the moon
// gives once it has bounced (`pack_museum.of_the_moon`).
float clouded(float moonlit) {
    return 1.0 - clamp(moonlit, 0.0, 1.0) * (1.0 - frame.moon_way.w);
}

// And how much of all the light there always is is still seen when the S of the end lights the
// room by itself: see `ending.rest`.
float beside_the_s() {
    return frame.heart[2].w > 0.0 ? frame.heart[2].w : 1.0;
}

// Whether a place is of the S on its fountain, or of the bell that is round it.
bool of_the_s(vec3 at) {
    return distance(at.xy, frame.pool.xy) < 1.2 && at.z > 1.2;
}

// How open a place is to what the S of the end sends round the room: under the board it
// stands on, among its legs, hardly at all, or they would come out as one yellow block. Where
// the board is, `ending.rs` and `last_valve.py` say.
float open_to_the_s(vec3 at) {
    if (frame.heart[2].r <= 0.0) return 1.0;
    vec3 off = at - frame.heart[0].xyz;
    float far = length(off.xy), under = step(-0.895, off.z) * step(off.z, -0.680) * step(far, 0.80);
    float outer = smoothstep(0.34, 0.74, far), low = smoothstep(-0.690, -0.880, off.z);
    return mix(1.0, mix(0.07, 0.80, outer) * mix(0.35, 1.0, low), under);
}

// Three lights that share their exponent, in the four bytes the museum's shapes
// have where others have their place in a sheet.
vec3 shared_light(vec2 place) {
    uint bits = uint(place.x * 65535.0 + 0.5) | uint(place.y * 65535.0 + 0.5) << 16u;
    return vec3(bits & 511u, bits >> 9u & 511u, bits >> 18u & 511u) * exp2(float(bits >> 27u) - 24.0);
}

// The light that comes to a point of the museum and doesn't change but for what
// is switched on, for something white: what falls on its corners, worked out in
// Blender, and the moon.
vec3 of_the_museum(vec3 at, vec3 n, vec3 still, vec3 later, float level, float chance) {
    vec3 found = still + later * level * shelved(at);
    float lit = dot(n, frame.moon_way.xyz);
    if (lit > 0.0) found += frame.moon_light.rgb * lit / PI * in_the_moon(at + n * 0.012, chance);
    return found * beside_the_s();
}

// No brighter than that, and still of its colour: with each channel cut by
// itself, the orange of a valve comes back yellow.
vec3 capped(vec3 light, float most) {
    return light * min(1.0, most / max(max(light.r, max(light.g, light.b)), 1e-4));
}

const vec3 NIGHT = vec3(0.50, 0.66, 1.0);

// Which way a surface faces. In the middle of a wire so thin that its sides
// cancel out there is none, and it is taken to face whoever looks.
vec3 way_of(vec3 facing, vec3 looks) {
    float size = length(facing);
    return size > 1e-3 ? facing / size : looks;
}

// The torch's light that gets to a surface off the things it falls on, out of
// the lamps `gather.frag` makes. Each is a little disc, so that it doesn't
// burn what it touches. What is in the way isn't looked at.
vec3 bounced(vec3 at, vec3 n) {
    vec3 found = vec3(0.0);
    // Written out one by one, in each of the places that ask for it, the program would be too
    // long for the card to have all of it at hand.
    [[dont_unroll]] for (int k = 0; k < LAMPS; k++) {
        vec4 where = lamps[k];
        vec3 way = where.xyz - at;
        float far = max(dot(way, way), 1e-8), in_front = max(dot(n, way), 0.0) * max(-dot(lamps[LAMPS + k].xyz, way), 0.0);
        // One that isn't there sends nothing.
        found += lamps[2 * LAMPS + k].rgb * (in_front / (far * (PI * far + where.w)));
    }
    return found;
}

// The night where nothing is, as `room.night_sky` has it.
const vec3 NIGHT_SKY = vec3(0.007, 0.0105, 0.019);

// What the high windows give to something that shines: what it sees straight
// ahead of its reflection, how far that is, and what gets to it from aside,
// which in anything a little rough is a good part of its shine.
struct High {
    vec3 straight;
    float far;
    vec3 aside;
};

// One of them, by its middle, half its size and which way it faces. Of all that
// a shine as rough as this takes in, its share is what it takes up (GGX, seen
// from the nearest of its points to the reflection: Karis, 2013).
void high_window(vec3 at, vec3 way, vec3 n, float a, vec3 middle, vec3 size, vec3 faces, float area, vec3 light,
                 inout High found) {
    float turned = dot(way, faces), far = dot(middle - at, faces) / (abs(turned) > 1e-4 ? turned : 1e-4);
    vec3 place = clamp(at + way * (far > 0.0 ? far : 1e3), middle - size, middle + size);
    vec3 l = place - at;
    float away = dot(l, l);
    l /= sqrt(away);
    float along = dot(way, l), bent = (0.5 + 0.5 * along) * (a * a - 1.0) + 1.0;
    float solid = area * abs(dot(l, faces)) / away, wide = a + 0.5 * sqrt(solid / PI);
    float share = min(solid * a * a / (4.0 * PI * bent * bent) * (a * a) / (wide * wide), 1.0);
    vec3 got = light * share * smoothstep(-0.05, 0.10, dot(n, l));
    float straight = far > 0.0 ? smoothstep(0.970, 0.999, along) : 0.0;
    found.straight += got * straight;
    found.aside += got * (1.0 - straight);
    if (straight > 0.0) found.far = min(found.far, far);
}

// The panes in the roof and the high windows behind whoever looks, as
// `room.py` has them. They are in no mirror: Blender only shows them to what
// shines.
High high_windows(vec3 at, vec3 way, vec3 n, float rough) {
    High found = High(vec3(0.0), 1e9, vec3(0.0));
    float a = max(rough * rough, 4e-4);
    for (int k = -1; k <= 1; k++)
        high_window(at, way, n, a, vec3(1.10 * float(k), 0.55, 3.54), vec3(0.43, 0.85, 0.0), vec3(0.0, 0.0, 1.0),
                    1.462, NIGHT * 0.55, found);
    for (int k = 0; k < 4; k++)
        high_window(at, way, n, a, vec3(-4.0 + 1.4 * float(k), -3.94, 2.575), vec3(0.375, 0.0, 0.575),
                    vec3(0.0, 1.0, 0.0), 0.8625, NIGHT * 1.5, found);
    return found;
}

// As rough as it is, and as what bends within a point of the picture makes it
// look: on the edge of a ball one point reflects half of the room, and read as
// if it were flat it would show another thing in every picture (Kaplanyan and
// others, 2016). `bent`, how much its way changes from one point to the next.
float rough_here(float rough, vec3 bent) {
    return sqrt(sqrt(pow(rough, 4.0) + min(0.5 * dot(bent, bent), 0.18)));
}

// How much of the torch's light that gets to something polished it sends to
// whoever looks, before its colour (GGX). The torch's bulb and its mirror have
// a size, so the shine is never a point.
float torch_shine(vec3 n, vec3 v, vec3 l, float far, float rough) {
    float lit = max(dot(n, l), 0.0), seen = max(dot(n, v), 1e-3);
    vec3 h = normalize(l + v);
    float nh = max(dot(n, h), 0.0);
    float a = max(rough, 0.045), k;
    a *= a;
    float wide = min(a + BULB / (2.0 * far), 1.0);
    float d = nh * nh * (wide * wide - 1.0) + 1.0;
    k = a * 0.5;
    float sent = wide * wide / (PI * d * d) * 0.25 * lit / ((seen * (1.0 - k) + k) * (lit * (1.0 - k) + k));
    // Nothing shows the bulb brighter than it is: seen aslant, the sum would.
    return min(sent, far * far / (PI * BULB * BULB));
}

// How much of what the torch makes shine on something that rough is seen. Where it has no shape,
// as on sheet steel, it isn't a lamp but a stain as wide as an arm, and in a dark room, with
// one's eyes used to it, all white.
float held_back(vec3 shone, float rough) {
    float shows = max(shone.r, max(shone.g, shone.b)) * frame.look.x, beyond = max(shows - 0.26, 0.0);
    float held = (shows - beyond + beyond / (1.0 + 2.6 * beyond)) / max(shows, 1e-6);
    return mix(1.0, held, smoothstep(0.16, 0.34, rough));
}

// How far from the `n`th mirror's place what it sees that way is, as
// `mirrors.rs` draws it.
float mirror_reach(float n, vec3 way) {
    vec3 across = abs(way);
    float depth = textureLod(samplerCubeArray(mirrored_depth, exact_sampler), vec4(way, n), 0.0).r;
    float ahead = MIRROR_NEAREST / max(depth, 0.0001);
    return ahead * length(way) / max(across.x, max(across.y, across.z));
}

// How many times 256 points to a side the light the mirrors keep has: see `mirrors.rs`.
float mirrors_finer() { return float(textureSize(samplerCubeArray(mirrored, smooth_sampler), 0).x) / 256.0; }

// What a mirror has that way, as blurred as the shine is `wide` by the time it
// gets there. Where the line ended in the air, or behind something, that isn't
// what is reflected: the more it `missed`, the more blurred. By the still light
// it hardly shows; under the torch it would, and it counts by how `sure` it is.
vec4 mirror_there(vec4 there, float reach, float missed, float wide, float sure) {
    float level = log2((wide * 1.6 + 0.3 * min(missed / max(reach, 0.01), 0.5)) * 256.0);
    vec4 light = textureLod(samplerCubeArray(mirrored, smooth_sampler), there, level + log2(mirrors_finer()));
    // What the torch does to it is kept with half of 256, however fine the rest is.
    if (sure > 0.0)
        light.rgb += sure * textureLod(samplerCubeArray(relit, smooth_sampler), there, level - 1.0).rgb;
    return light;
}

// What the `n`th mirror has where a line from `at` ends. The mirror was drawn
// from somewhere else, so the end is looked for: along the line, further apart
// the further it goes, until it gets behind something the mirror sees, and then
// closer and closer to where it did. `gone` is how far it was.
// `sure`, how near that place is to something the mirror does see.
vec4 mirror_seen(float n, vec3 at, vec3 way, float rough, out float gone, out float sure) {
    vec3 from = at - frame.mirrors[int(n)].xyz;
    float before = 0.0, reach = 0.0;
    gone = 0.004;
    for (int k = 0; k < 17; k++) {
        vec3 there = from + way * gone;
        reach = mirror_reach(n, there);
        float behind = length(there) - reach;
        // Far behind it, it goes past: what the mirror sees there is before.
        if (behind > 0.001 && behind < (gone - before) * 1.5 + 0.002) {
            float after = gone;
            for (int j = 0; j < 4; j++) {
                gone = 0.5 * (before + after);
                there = from + way * gone;
                reach = mirror_reach(n, there);
                if (length(there) > reach + 0.001) after = gone;
                else before = gone;
            }
            break;
        }
        before = gone;
        gone *= 1.5;
    }
    float missed = abs(reach - length(from + way * gone));
    sure = 1.0 - smoothstep(0.02, 0.20, missed / (gone + 0.004));
    return mirror_there(vec4(from + way * gone, n), reach, missed, max(rough * rough * gone / max(reach, 0.01), 0.004 / mirrors_finer()), sure);
}

// The same for the panes, that only look at the mirrors of the room: with
// nothing near in them, trying as far as what the last try found is enough.
vec4 mirror_far(float n, vec3 at, vec3 way, float rough, out float gone, out float sure) {
    vec3 from = at - frame.mirrors[int(n)].xyz;
    float along = dot(from, way), away = dot(from, from), reach = mirror_reach(n, way);
    for (int k = 0; k < 4; k++) {
        gone = max(sqrt(max(along * along - away + reach * reach, 0.0)) - along, 0.0005);
        reach = mirror_reach(n, from + way * gone);
    }
    float missed = abs(reach - length(from + way * gone));
    sure = 1.0 - smoothstep(0.02, 0.20, missed / (gone + 0.004));
    return mirror_there(vec4(from + way * gone, n), reach, missed, max(rough * rough * gone / max(reach, 0.01), 0.004 / mirrors_finer()), sure);
}

// The same for what is rough: its reflection has no edges, so where it ends is
// looked for among distances as blurred as it is. Followed step by step, one
// point's would end on a thing and the next one's past it.
vec4 mirror_felt(float n, vec3 at, vec3 way, float rough, out float gone, out float sure) {
    vec3 from = at - frame.mirrors[int(n)].xyz;
    float along = dot(from, way), away = dot(from, from), reach = 0.0;
    // On a whole wall, any less blurred, where a thing ends would draw a line;
    // and the same all over it, or its own spots would draw it.
    float blurred = (shape.flags & (1024u | 65536u)) == 1024u ? 6.5 : 5.0;
    blurred += log2(mirrors_finer());
    vec3 there = way;
    // Any more tries, and two points side by side end up in different places.
    for (int k = 0; k < 2; k++) {
        reach = 1.0 / max(textureLod(samplerCubeArray(mirrored, smooth_sampler), vec4(there, n), blurred).a, 0.12);
        gone = max(sqrt(max(along * along - away + reach * reach, 0.0)) - along, 0.004);
        there = from + way * gone;
    }
    float missed = abs(reach - length(there));
    sure = 1.0 - smoothstep(0.05, 0.50, missed / (gone + 0.02));
    // A clean pane shows things sharp, though not quite where they are. As blurred
    // as the rest, a lamp far away would cross it as a big square of light.
    // Nor any sharper than a mirror's points are: a wall of valves would come out
    // as scattered squares.
    if (shape.kind == 2u) return mirror_there(vec4(there, n), reach, 0.0, ((shape.flags & 1024u) != 0u ? 0.0062 : 0.0025) / mirrors_finer(), sure);
    return mirror_there(vec4(there, n), reach, missed, max(rough * rough * gone / max(reach, 0.01), 0.008 / mirrors_finer()), sure);
}

// Which room of the museum a place is in, or the nearest.
float room_at(vec2 at) {
    float best = 0.0, least = 1e9;
    for (int k = 0; k < 4; k++) {
        vec4 room = frame.rooms[k];
        vec2 out_of = max(max(room.xy - at, at - room.zw), 0.0);
        float away = dot(out_of, out_of);
        if (away < least) {
            least = away;
            best = float(k);
        }
    }
    return best;
}

// How far out of all of the round's rooms and of the passages between them a place is, from
// nought to one: in the ones that go apart, or in the street. No mirror was drawn there, and
// the nearest ones have another room in them.
float beyond(vec2 at) {
    if (frame.moon_way.w <= 0.0) return 0.0;
    float least = 1e9;
    for (int k = 0; k < 4; k++) {
        vec4 room = frame.rooms[k];
        least = min(least, length(max(max(room.xy - at, at - room.zw), 0.0)));
    }
    return smoothstep(1.05, 1.40, least);
}

// What light there is where it is drawn, for what reflects there and has no mirrors: about as
// much as falls on it, once it has been sent back by what there is round it.
vec3 light_here = vec3(0.004);

#ifdef RAYS
#include "rays.glsl"
#include "guard.glsl"
#include "traced.glsl"
#endif

// What a polished thing sees round it, out of the mirrors nearest to it. For the
// room, and for anything as flat as a pane, those that only see the room: what
// is near would show that it was drawn from elsewhere.
vec3 around(vec3 at, vec3 way, vec3 n, float rough) {
#if defined(RAYS) && !defined(NO_GLASS)
    // Clean glass, in the museum. What is duller finds as much in the mirrors, and
    // what is solid has its own rays: see `cast.frag`.
    float by_ray = frame.moon_way.w > 0.0 && shape.kind == 2u ? 1.0 - smoothstep(0.05, 0.09, rough) : 0.0;
    vec3 found_by_ray = vec3(0.0);
    if (by_ray > 0.0) {
        found_by_ray = traced(at, way, n);
        if ((shape.flags & 1024u) == 0u) {
            High high = high_windows(at, way, n, rough);
            found_by_ray += high.straight + high.aside;
        }
        if (by_ray >= 1.0) return found_by_ray;
    }
#else
    const float by_ray = 0.0;
    const vec3 found_by_ray = vec3(0.0);
#endif
    int whole = int(frame.mirrors[0].w), room = int(frame.mirrors[1].w);
    bool far = (shape.flags & (16u | 32u | 128u)) != 0u && room > 0;
    int first = far ? whole : 0, end = far ? whole + room : whole;
    // The high windows are those of the room the case was lit in.
    High high = High(vec3(0.0), 1e9, vec3(0.0));
    if ((shape.flags & 1024u) == 0u) high = high_windows(at, way, n, rough);
    if (end == first) return NIGHT_SKY + high.straight + high.aside;
    float elsewhere = far ? beyond(at.xy) : 0.0;
    if (elsewhere >= 1.0) return mix(light_here * 0.35, found_by_ray, by_ray);
    // In the museum, only those of the same room: there are walls between.
    bool apart = far && frame.moon_way.w > 0.0;
    // A window can give on a passage that has no mirrors, and is of the room past
    // it: from nearer, it would show what is behind it as if it were in front.
    float mine = apart ? room_at(at.xy + n.xy * (shape.kind == 2u ? 1.2 : 0.4)) : 0.0, nearest = 1e9;
    for (int k = first; k < end; k++)
        if (!apart || frame.mirrors[k].w == mine) nearest = min(nearest, distance(at, frame.mirrors[k].xyz));
    vec3 found = vec3(0.0);
    float total = 0.0;
    for (int k = first; k < end; k++) {
        if (apart && frame.mirrors[k].w != mine) continue;
        float share = max(1.0 - distance(at, frame.mirrors[k].xyz) / (nearest * 1.6 + 0.01), 0.0);
        if (share <= 0.0) continue;
        // From a hair over the surface: seen aslant, it would find itself.
        vec3 from = at + n * 0.003;
        float gone, sure;
        vec4 seen;
        bool sharp = (shape.flags & 32768u) != 0u;
        // A cabinet's door, or a pane in the museum, has a whole room before it:
        // looked for exactly, what it reflects would come out in splinters.
        bool felt = shape.kind == 2u ? apart || (shape.flags & 16u) != 0u : !sharp && (!far || (shape.flags & 1024u) != 0u);
        if (felt) seen = mirror_felt(float(k), from, way, rough, gone, sure);
#ifndef TURNED
        // Step by step is dear: only for the glass that is in focus.
        else if (!far && (shape.flags & 256u) != 0u) seen = mirror_seen(float(k), from, way, rough, gone, sure);
#endif
        else seen = mirror_far(float(k), from, way, rough, gone, sure);
        // In a door, though, whether there is a window behind it all has an edge.
        float unused;
        if ((shape.flags & 16u) != 0u) mirror_far(float(k), from, way, rough, gone, unused);
        // Two mirrors seldom miss the same thing.
        share *= share * (0.03 + sure);
        // With another program working on the card, RADV 26.3 now and then
        // leaves part of a mirror spoiled: a point that isn't a number would
        // spread over the picture.
        if (any(isnan(seen)) || any(isinf(seen))) seen = vec4(0.0);
        float empty = 1.0 - smoothstep(0.0, 0.08, seen.a);
        // A window is seen when the mirror found nothing before it.
        float open = max(smoothstep(high.far - 0.6, high.far - 0.2, gone), empty);
        found += share * (seen.rgb + high.straight * open + NIGHT_SKY * empty);
        total += share;
    }
    found /= total;
    // They were drawn with everything on: until the great machine starts, what it
    // gives its room isn't there, and what is left is mostly the moon's.
    if (apart && mine == 1.0) found *= mix(vec3(0.10, 0.20, 0.40), vec3(1.0), frame.levels.y);
    found = mix(found, light_here * 0.35, elsewhere);
    return mix(found * beside_the_s() + high.aside, found_by_ray, by_ray);
}
