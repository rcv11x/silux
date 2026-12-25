#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"
#define NO_SHAPES
#include "chance.glsl"

// From light to what a screen shows, with the same curve the pictures of
// reference were made with, what a camera does to it, and the figures in a
// corner.

layout(push_constant, scalar) uniform Text {
    float exposure;
    float scale;      // screen points to each of a letter's
    uint count;
    uint letters[24]; // four to each
} text;

layout(location = 0) out vec4 shown;

// Letters of five by seven, a row to each number from the top.
const uint ROWS[33 * 7] = uint[](
    14, 17, 19, 21, 25, 17, 14,  // 0
    4, 12, 4, 4, 4, 4, 14,       // 1
    14, 17, 1, 2, 4, 8, 31,      // 2
    31, 2, 4, 2, 1, 17, 14,      // 3
    2, 6, 10, 18, 31, 2, 2,      // 4
    31, 16, 30, 1, 1, 17, 14,    // 5
    6, 8, 16, 30, 17, 17, 14,    // 6
    31, 1, 2, 4, 8, 8, 8,        // 7
    14, 17, 17, 14, 17, 17, 14,  // 8
    14, 17, 17, 15, 1, 2, 12,    // 9
    0, 0, 0, 0, 0, 0, 0,         // a space
    0, 0, 0, 0, 0, 12, 8,        // ,
    31, 16, 16, 30, 16, 16, 16,  // F
    30, 17, 17, 30, 16, 16, 16,  // P
    15, 16, 16, 14, 1, 1, 30,    // S
    0, 0, 26, 21, 21, 21, 21,    // m
    0, 0, 15, 16, 14, 1, 30,     // s
    0, 0, 0, 31, 0, 0, 0,        // -
    0, 4, 4, 31, 4, 4, 0,        // +
    14, 17, 17, 31, 17, 17, 17,  // A
    14, 17, 16, 16, 16, 17, 14,  // C
    30, 17, 17, 17, 17, 17, 30,  // D
    31, 16, 16, 30, 16, 16, 31,  // E
    14, 17, 16, 23, 17, 17, 15,  // G
    14, 4, 4, 4, 4, 4, 14,       // I
    16, 16, 16, 16, 16, 16, 31,  // L
    17, 27, 21, 21, 17, 17, 17,  // M
    17, 17, 25, 21, 19, 17, 17,  // N
    14, 17, 17, 17, 17, 17, 14,  // O
    31, 4, 4, 4, 4, 4, 4,        // T
    17, 17, 17, 17, 17, 17, 14,  // U
    17, 17, 17, 17, 17, 10, 4,   // V
    2, 4, 14, 17, 31, 17, 17);   // Á

bool inked(vec2 at) {
    ivec2 cell = ivec2(floor(at));
    if (cell.x < 0 || cell.y < 0 || cell.y >= 7) return false;
    uint which = uint(cell.x) / 6u, column = uint(cell.x) % 6u;
    if (which >= text.count || column >= 5u) return false;
    uint letter = (text.letters[which / 4u] >> (8u * (which % 4u))) & 255u;
    return (ROWS[letter * 7u + uint(cell.y)] >> (4u - column) & 1u) != 0u;
}

// How much of the light the lens spills, and how much darker its corners are.
const float SPILT = 0.055, CORNERS = 0.30;
// The film's own contrast over the curve, and how much more colour it has.
const float DEEPER = 1.16, RICHER = 1.10;

vec3 on_screen(ivec2 at, vec3 spilt, vec3 more, float open) {
    ivec2 last = textureSize(picture, 0) - 1;
    vec3 light = texelFetch(picture, clamp(at, ivec2(0), last), 0).rgb;
    light = (mix(light, spilt, SPILT) + more) * open;
    vec3 stops = (log2(max(light * text.exposure, 1e-9) / 0.18) + 10.0) / 16.5;
    float side = float(textureSize(tones, 0).x);
    vec3 where = (clamp(stops, 0.0, 1.0) * (side - 1.0) + 0.5) / side;
    vec3 shown = pow(max(textureLod(sampler3D(tones, smooth_sampler), where, 0.0).rgb, vec3(0.0)), vec3(DEEPER));
    return clamp(mix(vec3(dot(shown, vec3(0.2126, 0.7152, 0.0722))), shown, RICHER), 0.0, 1.0);
}

// The dust that floats in the torch's beam: one speck at most to each little cube
// of air, that drifts inside it, and the few nearest the line one looks along.
// The lens is looking at something else, so each is a soft spot, and out of the
// beam there is none: a white dot in the dark would pass for something broken.
vec3 motes(vec2 uv) {
    if (frame.look.w <= 0.0 || frame.moon_way.w <= 0.0) return vec3(0.0);
    const float CELL = 0.17, REACH = 3.4;
    vec3 end = scene_at(uv, texelFetch(depths, ivec2(gl_FragCoord.xy), 0).r), way = end - frame.eye.xyz;
    float far = length(way), now = frame.moon_light.w;
    way /= far;
    float most = min(far, REACH), point = distance(scene_at(uv + vec2(1.0 / float(textureSize(depths, 0).x), 0.0), 0.5),
                                                   scene_at(uv, 0.5)) / distance(scene_at(uv, 0.5), frame.eye.xyz);
    vec3 at = frame.eye.xyz / CELL, cell = floor(at), going = sign(way);
    vec3 each = abs(1.0 / mix(way, vec3(1e-6), lessThan(abs(way), vec3(1e-6))));
    vec3 next = (going * (cell - at) + going * 0.5 + 0.5) * each;
    vec3 found = vec3(0.0);
    for (int k = 0; k < 56; k++) {
        float gone = min(next.x, min(next.y, next.z)) * CELL;
        // Whether there is one, by the cheap draw: most cubes have none.
        if (drawn(uvec3(ivec3(cell)) * APART) < 944892805u) { // 0.22 of them
            vec3 chance = hash(cell + 731.0), more = hash(cell + 197.0);
            // It goes round slowly, never out of its cube.
            vec3 turn = now * (0.10 + 0.22 * more) + chance.yzx * 6.283;
            vec3 place = (cell + 0.24 + 0.52 * more + 0.20 * vec3(sin(turn.x), sin(turn.y), cos(turn.z))) * CELL;
            float along = dot(place - frame.eye.xyz, way);
            // The same light in a spot as wide as the lens leaves it, and never as
            // small as a point: some four across, further than which it is haze.
            float size = mix(0.00030, 0.00062, chance.y * chance.y);
            float wide = max(size + 0.0026 * abs(1.0 - along / max(frame.lens.x, 0.5)), 2.6 * point * along);
            float off = length(place - frame.eye.xyz - way * along);
            if (along > 0.30 && along < far - 0.05 && off < wide * 2.4) {
                vec3 l;
                float away, shown, share = size * size / (wide * wide);
                vec3 got = torch_light(place, -1.0, l, away, shown);
                float turned = dot(l, way);
                // Against the light it is much brighter than with it. And only the
                // beam itself: not what spills round it.
                got *= 0.42 / (1.36 - 0.72 * turned) * smoothstep(0.945, 0.985, dot(-l, frame.torch_way.xyz));
                // A flake shines more or less as it turns, never all at once.
                float shine = 0.65 + 0.35 * sin(now * (0.7 + chance.z) + chance.x * 40.0);
                found += got * shine * share * exp(-off * off / (wide * wide)) * smoothstep(0.30, 0.80, along)
                    * (1.0 - smoothstep(0.6, 1.0, along / REACH));
            }
        }
        if (gone > most) break;
        vec3 which = step(next.xyz, min(next.yzx, next.zxy));
        next += which * each;
        cell += which * going;
    }
    // Turning the head, the shutter spreads each along its way: `smear.frag` can't,
    // because they come after it, and its light is as much fainter as it is longer.
    vec3 there = scene_at(uv, frame.lens.w / 1.5);
    vec4 is = frame.now * vec4(there, 1.0), was = frame.before * vec4(there, 1.0);
    vec2 gone = (is.xy / is.w - was.xy / max(was.w, 1e-3)) * 0.25 * vec2(textureSize(picture, 0));
    found *= 0.85 / (1.0 + 0.6 * max(length(gone) - 0.5, 0.0));
    // Seen, but never the brightest thing there.
    const float MOST = 0.045;
    float bright = max(found.r, max(found.g, found.b)) * frame.look.x;
    return found / (1.0 + bright / MOST);
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec2 size = vec2(textureSize(picture, 0)), uv = gl_FragCoord.xy / size, from_middle = uv * 2.0 - 1.0;
    if (frame.panes.z > 1.5) {
        // Not the picture: how far from here each point was in the one before,
        // in 64ths of a point, for `flicker.rs` to follow it.
        vec2 gone = clamp(way_gone(here, uv) * size * 64.0 + 32768.0, vec2(0.0), vec2(65535.0));
        uvec2 whole = uvec2(gone + 0.5);
        shown = vec4(whole.x >> 8, whole.x & 255u, whole.y >> 8, whole.y & 255u) / 255.0;
        return;
    }
    vec3 spilt = textureLod(sampler2D(glares[0], smooth_sampler), uv, 0.0).rgb, more = motes(uv);
    float open = 1.0 - CORNERS * pow(dot(from_middle, from_middle) * 0.5, 1.4);
    vec3 colour = on_screen(here, spilt, more, open);
    // What joining many pictures takes from the finest detail is given back:
    // less where there is a strong edge already.
    vec3 a = on_screen(here + ivec2(1, 0), spilt, more, open), b = on_screen(here - ivec2(1, 0), spilt, more, open);
    vec3 c = on_screen(here + ivec2(0, 1), spilt, more, open), d = on_screen(here - ivec2(0, 1), spilt, more, open);
    vec3 least = min(colour, min(min(a, b), min(c, d))), most = max(colour, max(max(a, b), max(c, d)));
    vec3 room = sqrt(clamp(min(least, 1.0 - most) / max(most, 1e-3), 0.0, 1.0));
    float much = 0.16 * dot(room, vec3(0.333));
    colour = clamp((colour * (1.0 + 4.0 * much) - (a + b + c + d) * much), least, most);
    // The grain of a camera at night: more in the middle greys than in black or in
    // white. And half a step of noise, or eight bits draw bands in the dark.
    float grey = dot(colour, vec3(0.2126, 0.7152, 0.0722));
    vec3 chance = hash(vec3(gl_FragCoord.xy, mod(frame.lens.z, 512.0) + 3.0));
    float grain = (chance.x + chance.y - 1.0) * 0.020 * sqrt(clamp(grey, 0.0, 1.0)) * (1.0 - 0.7 * grey);
    if (frame.panes.z < 0.5) colour += grain + (noise_at(gl_FragCoord.xy) - 0.5) / 255.0;

    vec2 at = (gl_FragCoord.xy - vec2(9.0 * text.scale)) / text.scale;
    if (inked(at)) colour = vec3(0.95);
    else if (inked(at - vec2(0.5)) || inked(at + vec2(0.5, -0.5))) colour *= 0.15;
    shown = vec4(colour, 1.0);
}
