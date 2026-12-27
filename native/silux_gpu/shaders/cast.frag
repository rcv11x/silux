#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "cast.glsl"
#include "casting.glsl"

// One ray to the torch's bulb and one to what is reflected, from each point of
// the picture. Cast while each shape is drawn, where there are many tiny ones
// there would be several to a point, and none could be told from the one beside.
// What ends up blurred is left for `blurred.comp`.

layout(location = 0) out vec4 seen;   // and how far it is; -1, nothing was looked for; -2, not this time
layout(location = 1) out vec2 shade;  // how much of the bulb is seen, and how far what hides it is
layout(location = 2) out vec4 from_where;  // how far it is, which way it faces and how rough it is
layout(location = 3) out float all_round;  // how much of the light that bounces gets there; 2, nobody looked; 3, not this time

void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    seen = vec4(0.0, 0.0, 0.0, -1.0);
    shade = vec2(1.0, 0.0);
    all_round = 2.0;
    Spot spot = spot_of(here);
    from_where = vec4(spot.far, texelFetch(facing_samples, here, 0).xyz);
    if (spot.far <= 0.0) return;
    vec3 torch = texelFetch(torch_samples, here, 0).rgb, shine = texelFetch(shine_samples, here, 0).rgb;
    vec4 chance = chances(here);
    vec3 from = over(spot);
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
    bool truth = frame.look.y < 0.0;
    if (gets_some(texelFetch(bounced_samples, here, 0).rgb)) all_round = truth ? around_it(spot, from, chance) : 3.0;
    if (sent_of(shine) > LEAST_SENT) {
        if (spot.rough > BLURRED && !truth) seen.a = -2.0;
        else seen = reflected(spot, from, shine, chance);
    }
}
