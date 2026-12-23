#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// The night outside, where nothing else is.

layout(location = 0) out vec4 light;

void main() {
    if (frame.moon_way.w <= 0.0) discard;
    vec2 uv = gl_FragCoord.xy / vec2(textureSize(depths, 0));
    vec3 way = normalize(scene_at(uv, 0.0) - frame.eye.xyz);
    float up = max(way.z, 0.0), near = dot(way, frame.moon_way.xyz);
    vec3 sky = mix(vec3(0.0085, 0.0125, 0.0215), vec3(0.0034, 0.0056, 0.0125), sqrt(up));
    // Round the moon the air has some of its light.
    sky += vec3(0.010, 0.013, 0.018) * (exp((near - 1.0) * 60.0) + 2.5 * exp((near - 1.0) * 900.0));
    float disc = smoothstep(0.999945, 0.999955, near);
    light = vec4(mix(sky, vec3(1.9, 1.95, 1.85), disc), 1.0);
}
