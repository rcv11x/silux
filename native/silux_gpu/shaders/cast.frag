#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "cast.glsl"

// One ray to the torch's bulb and one to what is reflected, from each point of
// the picture. Cast while each shape is drawn, where there are many tiny ones
// there would be several to a point, and none could be told from the one beside.

layout(location = 0) out vec4 seen;   // and how far it is; under nought, nothing was looked for
layout(location = 1) out vec2 shade;  // how much of the bulb is seen, and how far what hides it is
layout(location = 2) out vec4 from_where;  // how far it is, which way it faces and how rough it is

// Four numbers for each point that fill it evenly with those round it, and never
// come back from one picture to the next (Jimenez, 2014; Roberts, 2018).
vec4 chances() {
    vec2 p = gl_FragCoord.xy;
    vec4 first = fract(52.9829189 * fract(vec4(dot(p, vec2(0.06711056, 0.00583715)),
                                               dot(p.yx + 23.0, vec2(0.06711056, 0.00583715)),
                                               dot(p + 71.0, vec2(0.06711056, 0.00583715)),
                                               dot(p.yx + 137.0, vec2(0.06711056, 0.00583715)))));
    return fract(first + mod(frame.lens.z, 4096.0) * vec4(0.7548776662, 0.5698402910, 0.8191725134, 0.6710436067));
}

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    seen = vec4(0.0, 0.0, 0.0, -1.0);
    shade = vec2(1.0, 0.0);
    float depth = texelFetch(depth_samples, here, 0).r;
    vec4 facing = texelFetch(facing_samples, here, 0);
    from_where = vec4(depth > 0.0 ? frame.lens.w / depth : 0.0, facing.xyz);
    if (depth <= 0.0) return;
    Spot spot = Spot(scene_at((vec2(here) + 0.5) / vec2(textureSize(depth_samples)), depth), from_where.x,
                     unfolded(facing.xy), facing.z);
    vec3 torch = texelFetch(torch_samples, here, 0).rgb, shine = texelFetch(shine_samples, here, 0).rgb;
    vec4 chance = chances();
    // From a hair over it: how far it is comes with an error that grows with it.
    float hair = 0.0004 + 0.0004 * spot.far;
    vec3 from = spot.at + spot.n * hair;
    if (max(torch.r, max(torch.g, torch.b)) * frame.look.x > 0.0003) {
        vec3 way = normalize(frame.torch_at.xyz - from);
        vec3 side = normalize(cross(way, abs(way.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0)));
        vec2 on = sqrt(chance.x) * BULB * vec2(cos(2.0 * PI * chance.y), sin(2.0 * PI * chance.y));
        vec3 to = frame.torch_at.xyz + side * on.x + cross(way, side) * on.y - from;
        float away = length(to);
        // The torch itself is about as deep as that.
        float hidden = hidden_at(from, to / away, away - 0.03);
        shade = hidden > 0.0 ? vec2(0.0, hidden) : vec2(1.0, 0.0);
    }
    if (max(shine.r, max(shine.g, shine.b)) > 0.0015) {
        vec3 way = reflect(normalize(spot.at - frame.eye.xyz), spot.n);
        float a = spot.rough * spot.rough;
        if (a > 0.0005) {
            // One of the many ways its tiny faces send it. The few that go
            // furthest aside are left out: they are the ones that leave sparks.
            float share = chance.z * 0.90, lean = a * sqrt(share / (1.0 - share)), angle = 2.0 * PI * chance.w;
            vec3 side = normalize(cross(way, abs(way.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0)));
            way = normalize(way + 2.0 * lean * (cos(angle) * side + sin(angle) * cross(way, side)));
        }
        way = normalize(way + spot.n * max(0.02 - dot(way, spot.n), 0.0) * 1.02);
        float far;
        seen.rgb = capped(seen_along(from, way, SOLID | CARD, far),mix(40.0, 8.0, smoothstep(0.02, 0.12, a)));
        seen.a = far;
    }
}
