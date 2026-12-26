#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_scalar_block_layout : require
#include "common.glsl"
#ifdef RAYS
#include "cast.glsl"
#endif
#include "waves.glsl"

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
layout(location = 3) out vec4 faces;
#endif

vec4 map(uint which) {
    return texture(sampler2D(sheets[shape.sheet * 4 + which], smooth_sampler), on_sheet);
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
    diffuse *= texture(sampler2D(finishes[which], again_sampler), on).rgb * even;
#ifndef TURNED
    // The same sheet, seven times as big, for no two metres to be alike.
    float broad = texture(sampler2D(finishes[which], again_sampler), on * 0.137 + 0.37).g * even;
    vec3 touch = texture(sampler2D(finishes[which + 1u], again_sampler), on).rgb;
    diffuse *= mix(1.0, broad, 0.6 * dirt);
    // What mops and shoes leave at the foot of a wall.
    float low = flat_one ? 0.0 : 1.0 - smoothstep(0.02, 0.45, at.z + (broad - 1.0) * 0.6);
    diffuse *= 1.0 - 0.30 * dirt * low;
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

// How the water of the courtyard slopes: slow and barely, as with no wind.
vec2 slope(vec2 on, float now) {
    const vec4 WAVES[7] = vec4[](vec4(2.1, 0.9, 1.1, 0.0026), vec4(-1.3, 2.7, 1.4, 0.0024), vec4(4.9, -3.1, 2.0, 0.0022),
                                 vec4(-6.3, -5.2, 2.6, 0.0019), vec4(9.7, 8.4, 3.3, 0.0016), vec4(-17.0, 11.0, 4.4, 0.0015),
                                 vec4(13.0, -27.0, 5.2, 0.0012));
    vec2 found = vec2(0.0);
    for (int k = 0; k < 7; k++)
        found += WAVES[k].xy / length(WAVES[k].xy) * WAVES[k].w * cos(dot(WAVES[k].xy, on) + WAVES[k].z * now);
    // And the rings of the drop that falls from the skylight: those of the last
    // one and what is left of the one before.
    if (frame.drip.w > 0.0) {
        vec2 off = on - frame.drip.xy;
        float away = max(length(off), 1e-3), since = mod(now - frame.drip.z, frame.drip.w);
        for (int k = 0; k < 2; k++, since += frame.drip.w) {
            float behind = 0.52 * since - away, wide = 0.055 + 0.075 * since;
            float high = 0.085 * exp(-0.62 * since) / (1.0 + 2.2 * away) * smoothstep(0.0, 0.05, since);
            found += off / away * high * exp(-behind * behind / (wide * wide)) * sin(behind * (52.0 / (1.0 + 0.5 * since)));
        }
    }
    // Where threads of water fall, rings that never stop: those of the two nearest.
    if (frame.falls.w > 0.0) {
        vec2 off = on - frame.falls.xy;
        float turn = 2.0 * PI / frame.falls.w, place = atan(off.y, off.x) / turn;
        if (abs(length(off) - frame.falls.z) < 1.3)
            for (int k = 0; k < 2; k++) {
                float angle = (floor(place) + float(k)) * turn;
                vec2 from = off - frame.falls.z * vec2(cos(angle), sin(angle));
                float away = max(length(from), 1e-3);
                float high = 0.055 * exp(-2.6 * away) * smoothstep(0.0, 0.03, away) * smoothstep(1.2, 0.8, away);
                found += from / away * high * cos(away * 46.0 - now * 17.0 + angle * 5.0);
            }
    }
    return found;
}

#ifndef TURNED
// What the pool sends back up of the moon, on what is over it: its waves gather it here
// and spread it there, and it dances on the walls and under the balcony. From each point
// one goes back to where on the water its light comes from.
vec2 rippled(vec2 on, float now) {
    const vec4 FINE[3] = vec4[](vec4(17.0, 6.0, 1.9, 0.0011), vec4(-9.0, 21.0, 2.3, 0.0010), vec4(26.0, -15.0, 2.9, 0.0007));
    vec2 found = slope(on, now);
    for (int k = 0; k < 3; k++)
        found += FINE[k].xy / length(FINE[k].xy) * FINE[k].w * cos(dot(FINE[k].xy, on) + FINE[k].z * now);
    return found;
}

vec3 danced(vec3 at, vec3 n) {
    const float WATER = -0.16, ISLAND = 2.2, STEP = 0.05, MORE = 4.0;
    vec3 way = frame.moon_way.xyz;
    float lit = dot(n, vec3(way.xy, -way.z));
    if (lit <= 0.0 || at.z < 0.35 || way.z < 0.05 || frame.pool.z <= frame.pool.x) return vec3(0.0);
    float gone = (at.z - WATER) / way.z;
    vec2 on = at.xy + way.xy * gone;
    vec2 in_it = min(on - frame.pool.xy, frame.pool.zw - on);
    float within = smoothstep(0.0, 0.4, min(in_it.x, in_it.y))
        * smoothstep(ISLAND, ISLAND + 0.2, distance(on, (frame.pool.xy + frame.pool.zw) * 0.5));
    if (within <= 0.0) return vec3(0.0);
    float moon = in_the_moon(vec3(on, WATER + 0.02), -1.0);
    if (moon <= 0.0) return vec3(0.0);
    float now = frame.moon_light.w;
    vec2 here = rippled(on, now);
    vec2 aside = (rippled(on + vec2(STEP, 0.0), now) - here) / STEP, up = (rippled(on + vec2(0.0, STEP), now) - here) / STEP;
    float spread = determinant(mat2(1.0) + 2.0 * gone * mat2(aside, up));
    // More than the water does send back, that is little: about what a camera held there
    // long enough would see.
    float sent = 0.02 + 0.98 * pow(1.0 - way.z, 5.0);
    return frame.moon_light.rgb * (lit / PI * moon * within * sent * MORE * min(1.0 / max(abs(spread), 1e-3), 5.0));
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
        fell = of_the_museum(at, n, still, of_corner_later, shape.silver.x, chance) * relief;
#ifndef TURNED
        fell += danced(at, n);
#endif
        still = diffuse * fell;
        // The lamps aren't in any mirror: of a metal, about what it would send
        // of a light that came from all over. The rest hardly shines but where a
        // lamp is seen in it: with more, what is printed goes grey.
        float metal = clamp((max(shine.r, max(shine.g, shine.b)) - 0.06) / 0.12, 0.0, 1.0);
        still += shine.rgb * fell * mix(0.10, 0.10 + 0.55 * shine.a, metal);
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
        // with them: an eye shuts for that part. As a white paper would be seen there.
        float falls = max(got.r, max(got.g, got.b)) * lit * frame.look.x / PI, over = max(falls - 0.9, 0.0);
        got *= (falls - over + over / (1.0 + 0.9 * over)) / max(falls, 1e-6);
        float vh = max(dot(v, normalize(l + v)), 0.0);
        vec3 fresnel = shine.rgb + (max(vec3(1.0 - rough), shine.rgb) - shine.rgb) * pow(1.0 - vh, 5.0);
        of_torch = (diffuse / PI * lit + torch_shine(n, v, l, far, rough) * fresnel * shown) * got;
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
    // Off something rough no bump can be told apart, and where one point's
    // reflection ends in the light and the next one's in a shadow, it would show.
    vec3 even = normalize(mix(n, smooth_way, smoothstep(0.12, 0.30, rough)));
    vec3 reflected;
#ifdef RAYS
    // Rougher than this, what is reflected has no edges, and the mirrors are as
    // good without the noise: some of each on the way there.
    float cast_share = frame.moon_way.w > 0.0 ? 1.0 - smoothstep(0.28, 0.38, rough) : 0.0;
    vec3 sends = of_around(shine.rgb, rough, seen);
    float how_rough = rough;
    if ((shape.flags & 8192u) != 0u) {
        // Each point of the water sends its own ray where its wave turns it.
        even = normalize(vec3(slope(at.xy, frame.moon_light.w), 1.0));
        sends = vec3(mix(0.02, 1.0, pow(1.0 - clamp(dot(v, even), 0.0, 1.0), 5.0)));
        // With one ray to each, what it reflects would end in teeth: a hair to each side.
        (cast_share = 1.0, how_rough = 0.045);
    }
    if ((shape.flags & 1024u) != 0u && abs(at.z) < 0.002 && smooth_way.z > 0.99 && (int(frame.panes.x) >> 6 & 1) == 1)
        cast_share = 0.0;
    of_shine = vec4(sends * cast_share * left, left);
    faces = vec4(folded(even), how_rough, 1.0);
    if (cast_share >= 1.0) reflected = vec3(0.0);
    else
#endif
#ifndef TURNED
    if ((shape.flags & 8192u) != 0u && (int(frame.panes.x) >> 5 & 1) == 1) {
        // The museum seen from under it, moved as its waves turn what it
        // reflects: what is far, more. Up and down moves more than aside.
        vec2 lean = slope(at.xy, frame.moon_light.w), size = vec2(textureSize(depths, 0));
        vec4 moved = frame.now * vec4(at + reflect(-v, normalize(vec3(lean, 1.0))) * 3.0, 1.0);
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
    reflected = around(at, reflect(-v, even), even, rough) * of_around(shine.rgb, rough, seen);
#ifdef RAYS
    reflected *= 1.0 - cast_share;
    // The high windows of the room the case was lit in, that no ray finds.
    if (cast_share > 0.0 && (shape.flags & 1024u) == 0u) {
        High high = high_windows(at, reflect(-v, even), even, rough);
        reflected += (high.straight + high.aside) * sends * cast_share;
    }
#endif
    if ((shape.flags & 1024u) != 0u) {
        for (int k = 0; k < 4; k++) {
            vec3 to_lamp, falls = of_the_lamp(k, at, n, chance, to_lamp);
            // Of one that never changes only its shine is missing: what it lights
            // was worked out in Blender.
            bool only_shine = frame.lamps[k].light.w < 0.0;
            if (!only_shine) still += (diffuse / PI + shine.rgb * rough * 0.3) * off_the_room(k, at) * PI;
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
