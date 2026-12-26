#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// A film's shutter is open for part of the time between one picture and the
// next, `panes.w` of it, and what crosses it meanwhile leaves its light along the
// way. Only the camera moves here fast enough for it to show: how far each point
// was, and where it was seen from before, tell how much. An eye has none: what it
// follows as it goes by is as sharp as if it stood still.

layout(location = 0) out vec4 light;

// As far as that, of the picture's width: more would hide what one turns to.
const float MOST = 0.022;

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec2 size = vec2(textureSize(settled, 0)), uv = gl_FragCoord.xy / size;
    vec2 way = frame.panes.w > 0.0 ? way_gone(here, uv) * frame.panes.w : vec2(0.0);
    way *= min(1.0, MOST / max(length(way * vec2(1.0, size.y / size.x)), 1e-6));
    float points = length(way * size);
    if (points < 1.0) {
        light = vec4(texelFetch(settled, here, 0).rgb, 1.0);
        return;
    }
    // Each reading takes in two points, so that far apart none is left out. With
    // fewer, and chance to say where, every edge that moves would come out dotted,
    // and with other dots in each picture.
    int many = clamp(int(points * 0.55) + 2, 3, 34);
    // For its truth, all of the way.
    if (frame.look.y < 0.0) many = 96;
    vec3 sum = vec3(0.0);
    for (int k = 0; k < many; k++) {
        vec2 on = uv + way * ((float(k) + 0.5) / float(many) - 0.5);
        sum += textureLod(sampler2D(settled, smooth_sampler), clamp(on, vec2(0.0005), vec2(0.9995)), 0.0).rgb;
    }
    light = vec4(sum / float(many), 1.0);
}
