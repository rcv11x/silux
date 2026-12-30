#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"
#define NO_SHAPES
#include "chance.glsl"

// The dust that floats in the torch's beam: one speck at most to each little cube
// of air round the eye, that drifts inside it. The lens is looking at something
// else, so each is a soft spot, and out of the beam there is none: a white dot in
// the dark would pass for something broken. Each is a square, worked out here.

layout(location = 0) out vec2 on;           // from its middle, in its own widths
layout(location = 1) flat out vec3 sends;
layout(location = 2) flat out float along;  // how far it is, as the lens counts it

const float CELL = 0.17, REACH = 3.4;
const int SIDE = 40;  // twice REACH, in cells

void main() {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    on = vec2(0.0);
    sends = vec3(0.0);
    along = 0.0;
    int n = gl_InstanceIndex;
    vec3 cell = floor(frame.eye.xyz / CELL) + vec3(n % SIDE, n / SIDE % SIDE, n / SIDE / SIDE) - float(SIDE / 2);
    // Whether there is one, by the cheap draw: most cubes have none.
    if (drawn(uvec3(ivec3(cell)) * APART) >= 1803886264u) return; // 0.42 of them
    float now = frame.moon_light.w;
    vec3 chance = hash(cell + 731.0), more = hash(cell + 197.0);
    // It goes round slowly, never out of its cube.
    vec3 turn = now * (0.10 + 0.22 * more) + chance.yzx * 6.283;
    vec3 place = (cell + 0.24 + 0.52 * more + 0.20 * vec3(sin(turn.x), sin(turn.y), cos(turn.z))) * CELL;
    vec4 where = frame.now * vec4(place, 1.0);
    float far = distance(place, frame.eye.xyz);
    along = where.w;
    if (where.w < 0.30 || far > REACH) return;
    vec3 l;
    float away, shown;
    vec3 got = torch_light(place, -1.0, l, away, shown);
    if (got.r <= 0.0) return;
    vec2 size_of_all = vec2(textureSize(depths, 0));
    // The same light in a spot as wide as the lens leaves it, and never as small as
    // a point: some five across.
    float metre = length(vec3(frame.now[0].x, frame.now[1].x, frame.now[2].x)) * 0.5 * size_of_all.x / where.w;
    float size = mix(0.00030, 0.00062, chance.y * chance.y);
    float wide = max(size + 0.0026 * abs(1.0 - far / max(frame.lens.x, 0.5)), 2.6 / metre);
    // Against the light it is much brighter than with it. And only the beam itself:
    // not what spills round it.
    vec3 way = (place - frame.eye.xyz) / far;
    got *= 1.50 / (1.36 - 0.72 * dot(l, way)) * smoothstep(0.945, 0.985, dot(-l, frame.torch_way.xyz));
    // A flake shines more or less as it turns, never all at once.
    float shine = 0.65 + 0.35 * sin(now * (0.7 + chance.z) + chance.x * 40.0);
    sends = got * shine * size * size / (wide * wide) * smoothstep(0.30, 0.80, far) * (1.0 - smoothstep(0.6, 1.0, far / REACH));
    // Turning the head, the shutter spreads each along its way: its light is as
    // much fainter as it is longer.
    vec4 was = frame.before * vec4(place, 1.0);
    vec2 gone = (where.xy / where.w - was.xy / max(was.w, 1e-3)) * 0.25 * size_of_all;
    sends *= 0.85 / (1.0 + 0.6 * max(length(gone) - 0.5, 0.0));
    // Seen, but never the brightest thing there.
    float bright = max(sends.r, max(sends.g, sends.b)) * frame.look.x;
    if (bright < 0.0004) return;
    sends /= 1.0 + bright / 0.085;
    const vec2 CORNERS[6] = vec2[](vec2(-1.0, -1.0), vec2(1.0, -1.0), vec2(1.0, 1.0), vec2(-1.0, -1.0), vec2(1.0, 1.0),
                                   vec2(-1.0, 1.0));
    on = CORNERS[gl_VertexIndex] * 2.4;
    gl_Position = vec4(where.xy / where.w + on * wide * metre * 2.0 / size_of_all, 0.5, 1.0);
}
