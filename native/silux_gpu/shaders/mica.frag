#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// A cleaved leaf of mica, as `surfaces.mica` has it: cloudy, it sends light
// back and lets some through. What is behind it is hardly seen, so it hides it
// as far as the lens is concerned.

layout(location = 0) in vec3 at;
layout(location = 1) centroid in vec3 facing;
layout(location = 5) centroid in vec3 still;

layout(location = 0) out vec4 light;
#ifdef OVER_RAYS
// It covers as much of what the rays have still to finish: see `cast.glsl`.
layout(location = 1) out vec4 by_torch;
layout(location = 2) out vec4 of_shine;
layout(location = 3) out vec4 of_bounce;
#endif

void main() {
    vec3 v = normalize(frame.eye.xyz - at), n = way_of(facing, v);
    // Both faces are there, a third of a millimetre apart: the near one is
    // enough, and counts for the two.
    if (dot(n, v) < 0.0) discard;
    float cloudy = smoothstep(0.35, 0.70, 0.5 + 0.7 * (cloud(at / 0.0060, 4) - 0.5));
    float body = 0.52 + 0.33 * cloudy, seen = max(dot(n, v), 1e-3);

    vec3 l;
    float far, shown;
    float side = dot(n, normalize(frame.torch_at.xyz - at)) < 0.0 ? -1.0 : 1.0;
    vec3 got = torch_light(at + n * side * 0.0009, noise_at(gl_FragCoord.xy), l, far, shown);
    float lit = dot(n, l);
    vec3 front = mix(vec3(0.50, 0.44, 0.35), vec3(0.72, 0.67, 0.58), cloudy) * 0.55 * max(lit, 0.0);
    vec3 through = vec3(0.74, 0.66, 0.53) * 0.45 * max(-lit, 0.0);
    float back = 0.05 + 0.95 * pow(1.0 - seen, 5.0);
    vec3 shine = around(at, reflect(-v, n), n, 0.16) * back * 0.55
        + got * torch_shine(n, v, l, far, 0.16) * 0.05 * 0.55 * shown;
    float covered = 1.0 - (1.0 - body) * (1.0 - body) * 0.7;
    light = vec4((got * (front + through) / PI + shine) * body + still * (2.0 - body), covered);
#ifdef OVER_RAYS
    by_torch = of_shine = of_bounce = vec4(vec3(0.0), covered);
#endif
}
