#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// A camera's shutter is open for half of the time between one picture and the
// next, and what crosses it meanwhile leaves its light along the way. Only the
// camera moves here fast enough for it to show: how far each point was, and
// where it was seen from before, tell how much. Without it each picture is as
// sharp as if the guard stood still, and a turn of his head goes by in jumps.

layout(location = 0) out vec4 light;

const float OPEN = 0.5;
// As far as that, of the picture's width: more would hide what one turns to.
const float MOST = 0.022;

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    vec2 size = vec2(textureSize(settled, 0)), uv = gl_FragCoord.xy / size;
    vec3 at = scene_at(uv, texelFetch(depths, here, 0).r);
    vec4 now = frame.now * vec4(at, 1.0), before = frame.before * vec4(at, 1.0);
    vec2 way = vec2(0.0);
    if (before.w > 0.0) way = (now.xy / now.w - before.xy / before.w) * 0.5 * OPEN;
    way *= min(1.0, MOST / max(length(way * vec2(1.0, size.y / size.x)), 1e-6));
    float points = length(way * size);
    if (points < 1.0) {
        light = vec4(texelFetch(settled, here, 0).rgb, 1.0);
        return;
    }
    // Close enough together for none to be told from the next.
    int many = clamp(int(points * 0.5) + 2, 3, 16);
    float first = noise_at(gl_FragCoord.xy);
    vec3 sum = vec3(0.0);
    for (int k = 0; k < many; k++) {
        vec2 on = uv + way * ((float(k) + first) / float(many) - 0.5);
        sum += textureLod(sampler2D(settled, smooth_sampler), clamp(on, vec2(0.0005), vec2(0.9995)), 0.0).rgb;
    }
    light = vec4(sum / float(many), 1.0);
}
