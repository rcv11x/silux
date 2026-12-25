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
    if (told.y > 3.5) return max(frame.strong[int(told.y + 0.5) - 4], told.z);
    float gone = since - told.x;
    if (gone <= 0.0) return 0.0;
    // Cold, it takes its time; a little too much, and then what it will be.
    float on = (1.0 - exp(-gone / 0.45)) * (1.0 + 0.35 * exp(-gone / 0.8));
    float way = told.y;
    if (way > 0.5 && way < 1.5) on *= 0.70 + 0.18 * sin(gone * 5.3) + 0.12 * sin(gone * 8.1 + 1.3);
    else if (way > 1.5 && way < 2.5) on *= mix(1.0, 0.012, smoothstep(2.5, 8.5, gone));
    else if (way > 2.5) on *= step(0.40, chance_of(floor(gone * 1.4 + told.z * 7.0), told.z));
    return on;
}

void main() {
    at = standing(point);
    facing = looking(normal.xyz);
    of_corner_later = (shape.flags & 1024u) != 0u ? shared_light(place) : vec3(0.0);
    on_sheet = place;
    of_corner_diffuse = linear(diffuse.rgb);
    of_corner_shine = vec4(linear(shine.rgb), shine.a);
    of_corner_still = still.rgb;
    if ((shape.flags & 5120u) == 5120u)
        of_corner_still *= of_corner_later.x > 0.0 || of_corner_later.y > 3.5
            ? coming_on(frame.levels.x, of_corner_later) : shape.silver.x;
    // An ember flies off white, and is red by the time it lies still.
    if ((shape.flags & 528384u) == 528384u)
        of_corner_still = mix(of_corner_still, vec3(0.92, 0.74, 0.50) * of_corner_still.r, frame.strong.z * frame.strong.z);
    gl_Position = frame.seen * vec4(standing(point), 1.0);
}
