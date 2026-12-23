#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// The haze over the picture. Its light comes from `air.frag`, at half the size:
// out of the four round each point, the ones that looked as far as it is. How
// much it hides is worked out here, point by point.

layout(location = 0) out vec4 light;

void main() {
    ivec2 last = textureSize(halved, 0) - 1;
    vec2 uv = gl_FragCoord.xy / vec2(textureSize(depths, 0));
    vec3 end = scene_at(uv, texelFetch(depths, ivec2(gl_FragCoord.xy), 0).r);
    float far = min(distance(end, frame.eye.xyz), 9.0);
    // Each of them looked through the first of its four points.
    vec2 on = (gl_FragCoord.xy - 0.5) * 0.5, base = floor(on), part = on - base;
    vec4 sum = vec4(0.0);
    for (int k = 0; k < 4; k++) {
        vec2 step = vec2(k & 1, k >> 1);
        vec4 found = texelFetch(halved, clamp(ivec2(base + step), ivec2(0), last), 0);
        vec2 near = mix(1.0 - part, part, step);
        sum += vec4(found.rgb, 1.0) * (near.x * near.y + 1e-3) / (0.02 + abs(found.a - far) / far);
    }
    light = vec4(sum.rgb / sum.a, 1.0 - exp(-frame.look.w * far));
}
