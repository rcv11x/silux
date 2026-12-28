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

float chance_of(float one, float other) {
    return fract(sin(one * 12.9898 + other * 78.233) * 43758.5453);
}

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
    // Cold, it takes its time; a little too much, and then what it will be.
    float on = (1.0 - exp(-gone / 0.45)) * (1.0 + 0.35 * exp(-gone / 0.8));
    float way = told.y;
    if (way > 0.5 && way < 1.5) on *= 0.70 + 0.18 * sin(gone * 5.3) + 0.12 * sin(gone * 8.1 + 1.3);
    else if (way > 1.5 && way < 2.5) on *= mix(1.0, 0.012, smoothstep(2.5, 8.5, gone));
    // Out, its glass is still there, lit by those beside it: black, it was a hole.
    else if (way > 2.5) on *= mix(0.004, 1.0, step(0.40, chance_of(floor(gone * 1.4 + told.z * 7.0), told.z)));
    return on;
}

// How bright a pilot of the servers is now: some are always on, and the rest come and go as
// they have work to do, each with its own number, not twice in a second. Once they beat
// together, as a heart does, from the door on: two knocks and a rest.
float of_a_pilot(vec3 told, vec3 there) {
    float now = frame.moon_light.w, pace = 0.7 + 0.6 * fract(told.y * 7.31);
    float works = step(0.42, chance_of(floor(now * pace + told.y * 19.0), told.y));
    float alone = told.x < 1.5 ? mix(0.10, 1.0, works) : 1.0;
    const float DOOR = 20.84, REST = 1.35;
    float beat = mod(now - max(there.x - DOOR, 0.0) * 0.045, REST);
    float first = (beat - 0.16) / 0.10, second = (beat - 0.48) / 0.13;
    float knocks = exp(-first * first) + 0.62 * exp(-second * second);
    return mix(alone, 0.22 + 1.25 * knocks, frame.apart.z);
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

void main() {
    vec3 point = point;
    if ((shape.flags & 4194304u) != 0u) point += running(normal.xyz, place);
    at = standing(point);
    facing = looking(normal.xyz);
    of_corner_later = (shape.flags & 2098176u) == 1024u ? shared_light(place) : vec3(0.0);
    on_sheet = place;
    of_corner_diffuse = linear(diffuse.rgb);
    of_corner_shine = vec4(linear(shine.rgb), shine.a);
    of_corner_still = still.rgb;
    if ((shape.flags & 2147483648u) != 0u) of_corner_still *= of_a_pilot(of_corner_later, at);
    else if ((shape.flags & 5120u) == 5120u)
        of_corner_still *= of_corner_later.x > 0.0 || of_corner_later.y > 3.5
            ? coming_on(frame.levels.x, of_corner_later) : shape.silver.x;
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
