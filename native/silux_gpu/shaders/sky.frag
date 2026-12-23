#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// The night outside, where nothing else is: a full moon, thin clouds that it
// lights, and the stars there are between them.

layout(location = 0) out vec4 light;

void main() {
    if (frame.moon_way.w <= 0.0) discard;
    vec2 uv = gl_FragCoord.xy / vec2(textureSize(depths, 0));
    vec3 way = normalize(scene_at(uv, 0.0) - frame.eye.xyz), moon = frame.moon_way.xyz;
    float up = max(way.z, 0.0), near = dot(way, moon), point = length(fwidth(way));
    vec3 sky = mix(vec3(0.0105, 0.0135, 0.0205), vec3(0.0030, 0.0050, 0.0115), pow(up, 0.55));

    // Clouds on a flat ceiling far up, drawn out by the wind and moving barely.
    vec2 on = way.xy / (up + 0.12) * vec2(1.1, 0.8) + frame.moon_light.w * vec2(0.0016, 0.0009);
    float cover = smoothstep(0.47, 0.74, cloud(vec3(on * vec2(1.0, 2.2), 0.5), 5)) * smoothstep(0.02, 0.20, up);
    float through = 1.0 - 0.80 * cover;

    // Round the moon the air has some of its light, and a cloud, a lot more.
    float halo = exp((near - 1.0) * 55.0) * 0.012 + exp((near - 1.0) * 700.0) * 0.030;
    sky += vec3(0.80, 0.92, 1.0) * halo;
    vec3 lit = vec3(0.0125, 0.0155, 0.0215) + vec3(0.88, 0.95, 1.0) * (halo * 2.2 + 0.010 * exp((near - 1.0) * 9.0));
    sky = mix(sky, lit, cover * 0.85);

    // Stars, one to a cell at most, as big as a point of the picture.
    vec3 cell = floor(way * 70.0);
    vec3 chance = hash(cell + 400.0);
    if (chance.x > 0.90) {
        vec3 star = normalize(cell + 0.2 + 0.6 * hash(cell + 900.0));
        float bright = pow(chance.y, 9.0) * 0.28 + 0.006;
        float away = length(way - star) / max(point * (0.75 + 1.2 * bright), 0.0003);
        sky += mix(vec3(1.0, 0.82, 0.62), vec3(0.72, 0.84, 1.0), chance.z) * bright * exp(-away * away * 1.6)
            * through * smoothstep(0.03, 0.30, up) * (1.0 - smoothstep(0.90, 0.995, near));
    }

    // The moon and its seas.
    float edge = acos(clamp(near, -1.0, 1.0)) / 0.0092;
    float disc = 1.0 - smoothstep(1.0 - point / 0.0092, 1.0 + point / 0.0092, edge);
    if (disc > 0.0) {
        vec3 place = (way - moon) / 0.0092;
        float seas = smoothstep(0.44, 0.60, cloud(place * 1.25 + 7.0, 4)), spots = cloud(place * 5.0, 3);
        vec3 face = vec3(1.60, 1.55, 1.42) * (0.62 + 0.38 * (1.0 - seas)) * (0.86 + 0.28 * spots);
        sky = mix(sky, face * (1.0 - 0.25 * edge * edge) * mix(1.0, 0.55, cover), disc);
    }
    // Past the roofs, the land: dark, and a little haze where it ends.
    sky = mix(sky, vec3(0.0022, 0.0026, 0.0036), smoothstep(0.004, -0.030, way.z));
    light = vec4(sky, 1.0);
}
