#version 460
#extension GL_GOOGLE_include_directive : require
#extension GL_EXT_scalar_block_layout : require
#include "common.glsl"
#include "standing.glsl"

layout(location = 0) in vec3 point;
layout(location = 1) in vec4 normal;
layout(location = 2) in vec2 place;
layout(location = 3) in vec4 diffuse;
layout(location = 4) in vec4 shine;
layout(location = 5) in vec4 still;

// The very same place as in `first.vert`.
invariant gl_Position;

layout(location = 0) out vec3 at;
layout(location = 1) out vec3 facing;
layout(location = 2) out vec2 on_sheet;
layout(location = 3) out vec3 of_corner_diffuse;
layout(location = 4) out vec4 of_corner_shine;
layout(location = 5) out vec3 of_corner_still;
layout(location = 6) out vec3 of_corner_later;

vec3 linear(vec3 curved) {
    return mix(curved / 12.92, pow((curved + 0.055) / 1.055, vec3(2.4)), greaterThan(curved, vec3(0.04045)));
}

#include "pilots.glsl"

// How much each valve and each little lamp of the great machine is on. `told`:
// how many seconds after the machine, in which way (0 for good, 1 it trembles, 2
// it goes out slowly, 3 it comes and goes as it counts, 4 to 7 with one of the
// lamps that change) and a number of its own.
// `great_machine.py` has the same ones. None changes three times in a second.
float coming_on(float since, vec3 told) {
    // With the light it gives round it; dead, only its two ends are left warm.
    // One that blows, `told.z` seconds after the machine: it goes white, and out; and the
    // ones of its shelf, that only go out. And the bulb over the way, that burns until it
    // bursts: see `mishaps.rs`.
    if (told.y > 9.5) {
        float on = 1.0 - exp(-max(since - told.x, 0.0) / 0.45);
        return on * mix(1.0, 0.03 * exp(-max(since - told.z, 0.0) / 3.0), smoothstep(0.0, 0.45, since - told.z));
    }
    if (told.y > 8.5) return frame.moon_light.w < 66.9 ? 0.6 + 0.9 * smoothstep(65.8, 66.9, frame.moon_light.w) : 0.0;
    if (told.y > 7.5) {
        float gone = since - told.z, on = 1.0 - exp(-max(since - told.x, 0.0) / 0.45);
        return gone < 0.0 ? on * (1.0 + 0.9 * smoothstep(-0.30, 0.0, gone)) : 1.9 * exp(-gone / 0.09) + 0.05 * exp(-gone / 2.0);
    }
    if (told.y > 3.5) return max(frame.strong[int(told.y + 0.5) - 4], told.z);
    float gone = since - told.x;
    if (gone <= 0.0) return 0.0;
    // Cold, it takes its time, and each its own: at first it hardly gives any light, and then
    // more and more; a little too much, and then what it will be.
    float way = told.y, slow = way < 0.5 ? mix(0.40, 0.95, told.z) : 0.45;
    float on = pow(1.0 - exp(-gone / slow), 1.7) * (1.0 + 0.35 * exp(-gone / 0.8));
    if (way > 0.5 && way < 1.5) on *= 0.70 + 0.18 * sin(gone * 5.3) + 0.12 * sin(gone * 8.1 + 1.3);
    else if (way > 1.5 && way < 2.5) on *= mix(1.0, 0.012, smoothstep(2.5, 8.5, gone));
    // Out, its glass is still there, lit by those beside it: black, it was a hole.
    else if (way > 2.5) on *= mix(0.004, 1.0, step(0.40, chance_of(floor(gone * 1.4 + told.z * 7.0), told.z)));
    return on;
}

// Water that falls runs down its thread, and the lower the more it gathers into drops.
// `along`: how far down it is, and which thread. How thick it is there, as a share of the
// thickest, is how long `way` is: see `debris.rs`.
vec3 running(vec3 way, vec2 along) {
    float now = frame.moon_light.w, low = smoothstep(0.30, 1.0, along.x);
    float wave = sin(along.x * 38.0 - now * 62.0 + along.y * 540.0) + 0.35 * sin(along.x * 91.0 - now * 105.0 + along.y * 971.0);
    // Each drop is round at both ends, and between one and the next there is nothing.
    float gathered = 1.55 * sqrt(clamp((wave + 0.15) / 1.10, 0.0, 1.0));
    return way * shape.turn[0].y * (mix(1.0 + 0.10 * wave, gathered, low) - 1.0);
}

// How far each corner of a pilot is moved for it not to get lost, from a few steps away, between
// one point of the picture and the next: up to a couple of points, but from near never so much
// that it touches the one beside it. Along the aisle the cabinets are seen nearly edge on, and what is
// flat on them is nothing: there it stands out, as the lens of one does.
vec3 seen_from_afar(vec3 point) {
    const float AISLE = 4.4;
    int corner = int(shared_light(place).z * 512.0 + 0.5) - 1;
    if (corner < 0) return vec3(0.0);
    vec3 side = vec3(corner & 1, corner >> 1 & 1, corner >> 2 & 1) * 2.0 - 1.0;
    float across = length(vec3(frame.now[0][0], frame.now[1][0], frame.now[2][0])) * float(textureSize(depths, 0).x);
    float far = distance(point, frame.eye.xyz), wanted = 2.2 * far / across, out_way = point.y > AISLE ? -1.0 : 1.0;
    // From the door nobody tells one from the next, and they may be as big as the space between.
    float most = mix(0.0022, 0.0046, smoothstep(3.0, 8.0, far));
    vec2 grows = clamp(vec2(wanted - 0.0011, 2.0 * wanted - 0.0008), 0.0, most) * vec2(1.0, 2.0);
    return vec3(side.x * grows.x, side.y == out_way ? out_way * grows.y : 0.0, side.z * grows.x);
}

void main() {
    vec3 point = point;
    if ((shape.flags & 4194304u) != 0u) point += running(normal.xyz, place);
    if ((shape.flags & 2147483648u) != 0u) point += seen_from_afar(point);
    at = standing(point);
    facing = looking(normal.xyz);
    of_corner_later = (shape.flags & 2098176u) == 1024u ? shared_light(place) : vec3(0.0);
    on_sheet = place;
    of_corner_diffuse = linear(diffuse.rgb);
    of_corner_shine = vec4(linear(shine.rgb), shine.a);
    of_corner_still = still.rgb;
    if ((shape.flags & 2147483648u) != 0u) of_corner_still *= of_a_pilot(of_corner_later, at);
    else if ((shape.flags & 5120u) == 5120u) {
        bool told = of_corner_later.x > 0.0 || of_corner_later.y > 3.5;
        float on = told ? coming_on(frame.levels.x, of_corner_later) : shape.silver.x;
        // What gets hot is a dull red before it is orange, and goes back to it as it cools.
        of_corner_still *= on * (told ? mix(vec3(1.0, 0.36, 0.12), vec3(1.0), smoothstep(0.0, 0.75, on)) : vec3(1.0));
    }
    // The S, once it is of the end.
    if ((shape.flags & 4096u) != 0u && shape.silver.y > 0.0) of_corner_still = frame.heart[1].rgb;
    // An ember flies off white, and is red by the time it lies still.
    if ((shape.flags & 528384u) == 528384u)
        of_corner_still = mix(of_corner_still, vec3(0.92, 0.74, 0.50) * of_corner_still.r, frame.strong.z * frame.strong.z);
    // And one that cools by itself: as small as it gets, so red. See `ending.rs`.
    if ((shape.flags & 67108864u) != 0u) {
        uint first = piece() * 6u;
        float hot = clamp(length(vec3(moved[first].x, moved[first + 1u].x, moved[first + 2u].x)), 0.0, 1.0);
        vec3 cools = mix(vec3(0.075, 0.0060, 0.0010), vec3(0.62, 0.20, 0.035), smoothstep(0.12, 0.60, hot));
        of_corner_still = still.r * mix(cools, vec3(1.0, 0.66, 0.30), smoothstep(0.55, 1.0, hot));
    }
    else if ((shape.flags & 1024u) != 0u) of_corner_still *= fed(at) * clouded(still.a);
    gl_Position = frame.seen * vec4(standing(point), 1.0);
}
