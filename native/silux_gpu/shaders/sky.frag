#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// The night outside, where nothing else is: a nearly full moon, thin clouds that it
// lights, and the stars there are between them.

layout(location = 0) out vec4 light;

// Half as wide as it is seen, in radians: twice what it really is, which is how
// it is remembered. And its picture, the last of the museum's finishes.
const float MOON = 0.0092;
const uint ITS_FACE = 22u;

void main() {
    if (frame.moon_way.w <= 0.0) discard;
    vec2 uv = gl_FragCoord.xy / vec2(textureSize(depths, 0));
    vec3 way = normalize(scene_at(uv, 0.0) - frame.eye.xyz), moon = frame.moon_way.xyz;
    float up = max(way.z, 0.0), near = dot(way, moon), point = length(fwidth(way));
    vec3 sky = mix(vec3(0.0105, 0.0135, 0.0205), vec3(0.0030, 0.0050, 0.0115), pow(up, 0.55));

    // Clouds on a flat ceiling far up, drawn out by the wind and moving barely.
    vec2 on = way.xy / (up + 0.12) * vec2(1.1, 0.8) + frame.moon_light.w * vec2(0.0016, 0.0009);
    float cover = smoothstep(0.47, 0.74, cloud(vec3(on * vec2(1.0, 2.2), 0.5), 5)) * smoothstep(0.02, 0.20, up);
    // And the one that goes over the moon now and then, thicker: see `museum.rs`.
    float veil = 1.0 - frame.moon_way.w;
    if (veil > 0.0) {
        float torn = cloud(vec3(on * vec2(1.6, 2.6) + 7.0, 1.5), 4), round_it = smoothstep(0.88, 0.985, near);
        cover = max(cover, smoothstep(1.0 - veil, 1.35 - veil, torn * 0.8 + 0.45) * round_it);
    }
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

    // The moon, with the face it has: a picture of it as it is that night, which
    // `moon.py` makes out of NASA's map.
    float edge = acos(clamp(near, -1.0, 1.0)) / MOON;
    float disc = 1.0 - smoothstep(1.0 - point / MOON, 1.0 + point / MOON, edge);
    vec3 right = normalize(cross(moon, vec3(0.0, 0.0, 1.0)));
    vec2 place = vec2(dot(way, right), dot(way, cross(right, moon))) / MOON * 0.5 + 0.5;
    vec2 across = dFdx(place), down = dFdy(place);
    if (disc > 0.0) {
        vec3 face = textureGrad(sampler2D(finishes[ITS_FACE], smooth_sampler), place, across, down).rgb;
        sky = mix(sky, face * vec3(2.05, 2.00, 1.86) * mix(1.0, 0.55, cover) * (1.0 - 0.75 * veil), disc);
    }
    // At the end the day breaks: from the side of the sun, orange low down and blue high up,
    // and the clouds, pink. What there was of the night is left behind it.
    if (frame.sky.a > 0.0) {
        vec3 towards = normalize(frame.lamps[1].at.xyz - frame.heart[0].xyz);
        float there = 0.5 + 0.5 * dot(normalize(way.xy + 1e-4), normalize(towards.xy));
        vec3 low = mix(vec3(0.42, 0.30, 0.34), vec3(1.15, 0.52, 0.22), there), high = vec3(0.16, 0.25, 0.46);
        vec3 day = mix(low, high, smoothstep(0.0, 0.62, up)) + vec3(0.42, 0.20, 0.17) * cover * (0.4 + 0.6 * there);
        sky = mix(sky, day, frame.sky.a);
    }
    // Past the roofs, the land: dark, and a little haze where it ends.
    sky = mix(sky, vec3(0.0022, 0.0026, 0.0036), smoothstep(0.004, -0.030, way.z));
    light = vec4(sky, 1.0);
}
