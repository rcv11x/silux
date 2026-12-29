#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"
#define NO_SHAPES
#include "chance.glsl"

// From light to what a screen shows, with the same curve the pictures of
// reference were made with, what a camera does to it, and what is written over it.

struct Written {
    ivec2 at;         // where it goes
    ivec2 from;       // from where on its page
    ivec2 size;
    float share;      // and how much of it is seen: with nought, there is nothing
};

layout(push_constant, scalar) uniform Text {
    float exposure;
    float thick;      // points to a line of the curve
    ivec2 curve_at;   // where the curve goes, and how big it is
    ivec2 curve_size;
    Written over[3];
} text;

// What the panes reflect, with rays: see `kept.frag`.
layout(set = 0, binding = 63) uniform texture2D kept_now;

// How long the last pictures took: see `trace.rs`.
layout(set = 0, binding = 46, scalar) readonly buffer Trace {
    float phase;
    float height;
    float mean;
    float unused;
    vec2 each[208];
} trace;

layout(location = 0) out vec4 shown;

bool within(ivec2 on, ivec2 size) {
    return all(greaterThanEqual(on, ivec2(0))) && all(lessThan(on, size));
}

// How high the curve is there, from its foot, as a share of all it can be: a picture that
// took much longer than the rest is a peak of its own. Under nought, nothing has been timed
// yet as far back as that.
float took_at(int n) {
    vec2 one = trace.each[clamp(n, 0, 206)];
    return one.x <= 0.0 ? -1.0 : min(max(one.x, one.y) / max(trace.height, 1e-3), 1.0);
}

// The curve of the last pictures, over what is behind: a thin line, with the same soft
// shade as the letters have.
vec3 curved(vec2 on, vec2 size, vec3 colour) {
    const vec3 WHITE = vec3(0.95, 0.94, 0.92);
    const float LAST = 207.0;
    float along = on.x / size.x * LAST + trace.phase - 0.5, step_wide = size.x / LAST;
    int n = int(floor(along));
    // To the nearest of the few pieces round it: a peak is steep, and seen only from its own
    // column it would be as thick as it is tall.
    float off = 1e6;
    int reach = int(ceil(5.0 * text.thick / step_wide));
    for (int k = -reach; k <= reach; k++) {
        float one = took_at(n + k), other = took_at(n + k + 1);
        if (one < 0.0 || other < 0.0 || n + k < 0) continue;
        vec2 a = vec2((float(n + k) - along) * step_wide, size.y * (1.0 - one) - on.y);
        vec2 way = vec2(step_wide, size.y * (one - other));
        off = min(off, length(a + way * clamp(-dot(a, way) / dot(way, way), 0.0, 1.0)));
    }
    colour *= 1.0 - 0.34 * (1.0 - smoothstep(0.5 * text.thick, 5.0 * text.thick, off));
    return mix(colour, WHITE, 0.92 * clamp(0.62 * text.thick + 0.5 - off, 0.0, 1.0));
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
        } else if (frame.panes.z > 2.5 && (int(frame.panes.x) >> 12 & 15) != 0) {
            // And of what a pane does, where there are rays, as `kept.frag` does.
            float far = texelFetch(kept_now, here, 0).a;
            vec4 image = vec4(frame.eye.xyz + normalize(scene_at(uv, 0.1) - frame.eye.xyz) * far, 1.0);
            vec4 now = frame.now * image, was = frame.before * image;
            if (far > 0.0 && was.w > 0.0) way = (was.xy / was.w - now.xy / now.w) * 0.5;
        }
        vec2 gone = clamp(way * size * 64.0 + 32768.0, vec2(0.0), vec2(65535.0));
        uvec2 whole = uvec2(gone + 0.5);
        shown = vec4(whole.x >> 8, whole.x & 255u, whole.y >> 8, whole.y & 255u) / 255.0;
        return;
    }
    vec3 spilt = textureLod(sampler2D(glares[0], smooth_sampler), uv, 0.0).rgb;
    float open = 1.0 - CORNERS * pow(dot(from_middle, from_middle) * 0.5, 1.4);
    vec3 colour = on_screen(here, spilt, open);
    // What joining many pictures takes from the finest detail is given back: less where
    // there is a strong edge already, and more while one moves, for each picture is then
    // read between the points of the one before.
    vec3 a = on_screen(here + ivec2(1, 0), spilt, open), b = on_screen(here - ivec2(1, 0), spilt, open);
    vec3 c = on_screen(here + ivec2(0, 1), spilt, open), d = on_screen(here - ivec2(0, 1), spilt, open);
    vec3 least = min(colour, min(min(a, b), min(c, d))), most = max(colour, max(max(a, b), max(c, d)));
    vec3 room = sqrt(clamp(min(least, 1.0 - most) / max(most, 1e-3), 0.0, 1.0));
    float moves_by = smoothstep(0.2, 2.0, length(way_gone(here, uv) * size));
    float much = mix(0.22, 0.32, moves_by) * dot(room, vec3(0.333));
    colour = clamp((colour * (1.0 + 4.0 * much) - (a + b + c + d) * much), least, most);
    // The grain of a camera at night: more in the middle greys than in black or in
    // white. And half a step of noise, or eight bits draw bands in the dark.
    float grey = dot(colour, vec3(0.2126, 0.7152, 0.0722));
    vec3 chance = hash(vec3(gl_FragCoord.xy, mod(frame.lens.z, 512.0) + 3.0));
    float grain = (chance.x + chance.y - 1.0) * 0.020 * sqrt(clamp(grey, 0.0, 1.0)) * (1.0 - 0.7 * grey);
    if (frame.panes.z < 0.5) colour += grain + (noise_at(gl_FragCoord.xy) - 0.5) / 255.0;

    for (int k = 0; k < 3; k++) {
        ivec2 on = here - text.over[k].at;
        if (text.over[k].share <= 0.0 || !within(on, text.over[k].size)) continue;
        vec4 ink = texelFetch(written, on + text.over[k].from, 0) * text.over[k].share;
        colour = colour * (1.0 - ink.a) + ink.rgb;
    }
    ivec2 on = here - text.curve_at;
    if (within(on, text.curve_size)) colour = curved(vec2(on) + 0.5, vec2(text.curve_size), colour);
    shown = vec4(colour, 1.0);
}
