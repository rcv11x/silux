#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// From light to what a screen shows, with the same curve the pictures of
// reference were made with, and the figures in a corner.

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

vec3 on_screen(ivec2 at) {
    ivec2 last = textureSize(settled, 0) - 1;
    vec3 light = texelFetch(settled, clamp(at, ivec2(0), last), 0).rgb;
    vec3 stops = (log2(max(light * text.exposure, 1e-9) / 0.18) + 10.0) / 16.5;
    float side = float(textureSize(tones, 0).x);
    vec3 where = (clamp(stops, 0.0, 1.0) * (side - 1.0) + 0.5) / side;
    return textureLod(sampler3D(tones, smooth_sampler), where, 0.0).rgb;
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec3 colour = on_screen(here);
    // What joining many pictures takes from the finest detail is given back:
    // less where there is a strong edge already.
    vec3 a = on_screen(here + ivec2(1, 0)), b = on_screen(here - ivec2(1, 0));
    vec3 c = on_screen(here + ivec2(0, 1)), d = on_screen(here - ivec2(0, 1));
    vec3 least = min(colour, min(min(a, b), min(c, d))), most = max(colour, max(max(a, b), max(c, d)));
    vec3 room = sqrt(clamp(min(least, 1.0 - most) / max(most, 1e-3), 0.0, 1.0));
    float much = 0.16 * dot(room, vec3(0.333));
    colour = clamp((colour * (1.0 + 4.0 * much) - (a + b + c + d) * much), least, most);
    // Half a step of noise, or eight bits draw bands in the dark.
    colour += (noise_at(gl_FragCoord.xy) - 0.5) / 255.0;

    vec2 at = (gl_FragCoord.xy - vec2(9.0 * text.scale)) / text.scale;
    if (inked(at)) colour = vec3(0.95);
    else if (inked(at - vec2(0.5)) || inked(at + vec2(0.5, -0.5))) colour *= 0.15;
    shown = vec4(colour, 1.0);
}
