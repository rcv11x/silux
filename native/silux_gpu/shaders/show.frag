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

vec3 on_screen(ivec2 at, vec3 spilt, float open) {
    ivec2 last = textureSize(picture, 0) - 1;
    vec3 light = texelFetch(picture, clamp(at, ivec2(0), last), 0).rgb;
    light = mix(light, spilt, SPILT) * open;
    vec3 stops = (log2(max(light * text.exposure, 1e-9) / 0.18) + 10.0) / 16.5;
    float side = float(textureSize(tones, 0).x);
    vec3 where = (clamp(stops, 0.0, 1.0) * (side - 1.0) + 0.5) / side;
    vec3 shown = pow(max(textureLod(sampler3D(tones, smooth_sampler), where, 0.0).rgb, vec3(0.0)), vec3(DEEPER));
    return clamp(mix(vec3(dot(shown, vec3(0.2126, 0.7152, 0.0722))), shown, RICHER), 0.0, 1.0);
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec2 size = vec2(textureSize(picture, 0)), uv = gl_FragCoord.xy / size, from_middle = uv * 2.0 - 1.0;
    if (frame.panes.z > 1.5) {
        // Not the picture: how far from here each point was in the one before,
        // in 64ths of a point, for `flicker.rs` to follow it.
        vec2 way = way_gone(here, uv);
        if (frame.panes.z > 2.5 && (int(frame.panes.x) >> 6 & 1) == 1
            && abs(scene_at(uv, texelFetch(depths, here, 0).r).z) < 0.003) {
            // Of what the floor reflects, as `settle.frag` follows it.
            vec4 image = vec4(scene_at(uv, textureLod(sampler2D(in_floor_depth, exact_sampler), uv, 0.0).r), 1.0);
            vec4 now = frame.now * image, was = frame.before * image;
            if (was.w > 0.0) way = (was.xy / was.w - now.xy / now.w) * 0.5;
        }
        vec2 gone = clamp(way * size * 64.0 + 32768.0, vec2(0.0), vec2(65535.0));
        uvec2 whole = uvec2(gone + 0.5);
        shown = vec4(whole.x >> 8, whole.x & 255u, whole.y >> 8, whole.y & 255u) / 255.0;
        return;
    }
    vec3 spilt = textureLod(sampler2D(glares[0], smooth_sampler), uv, 0.0).rgb;
    float open = 1.0 - CORNERS * pow(dot(from_middle, from_middle) * 0.5, 1.4);
    vec3 colour = on_screen(here, spilt, open);
    // What joining many pictures takes from the finest detail is given back:
    // less where there is a strong edge already.
    vec3 a = on_screen(here + ivec2(1, 0), spilt, open), b = on_screen(here - ivec2(1, 0), spilt, open);
    vec3 c = on_screen(here + ivec2(0, 1), spilt, open), d = on_screen(here - ivec2(0, 1), spilt, open);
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
