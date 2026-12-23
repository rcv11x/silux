#version 460
#extension GL_GOOGLE_include_directive : require
#include "common.glsl"
#include "chance.glsl"

// Glass over what is already drawn: what it reflects is added, and only what
// it covers is taken away. What is on it (dust, fingers, the even film every
// pane has) is worked out from where it is, as `surfaces.py` does.

layout(location = 0) in vec3 at;
layout(location = 1) in vec3 facing;
// What it sends of the lights that never change, worked out in Blender.
layout(location = 5) in vec3 still;

layout(location = 0) out vec4 light;

// Dust that has settled: specks of every size, most of them tiny.
float specks(vec2 on, float cell, float biggest, float blur) {
    vec2 p = on / cell, base = floor(p);
    float found = 0.0;
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++) {
            vec2 c = base + vec2(x, y);
            vec3 chance = hash(vec3(c, cell * 9000.0));
            // They are little balls, and the glass cuts through a few.
            float radius = pow(chance.x, 5.0) * biggest, deep = chance.z - 0.5;
            if (abs(deep) >= radius) continue;
            radius = sqrt(radius * radius - deep * deep);
            float away = length(p - c - hash(vec3(c, 7.0 + cell * 5000.0)).xy);
            // Smaller than a point of the screen it still sends its share.
            float share = min(1.0, radius * radius / (blur * blur));
            float wide = max(radius, blur);
            found = max(found, share * (0.35 + 0.65 * chance.y) * (1.0 - smoothstep(wide * 0.7, wide * 1.3, away)));
        }
    return found;
}

// Who has touched the front pane, as `room.py` has them: where, half its width
// and its length, turn, how greasy and how far it was dragged down.
const float RIDGE = 0.00115;
const int FINGERS = 3;
const vec4 FINGER[FINGERS] = vec4[](
    vec4(-0.232, 1.186, 0.0105, 0.0185), vec4(-0.292, 1.112, 0.0135, 0.0205), vec4(-0.262, 1.258, 0.0095, 0.0145));
const vec3 TOUCH[FINGERS] = vec3[](vec3(-0.24, 1.0, 0.0), vec3(0.52, 0.50, 0.0), vec3(0.10, 0.50, 0.046));

float prints(vec3 p, float point) {
    float total = 0.0;
    for (int k = 0; k < FINGERS; k++) {
        vec4 finger = FINGER[k];
        vec3 touch = TOUCH[k];
        vec2 d = p.xz - finger.xy;
        if (abs(d.x) > 0.05 || abs(d.y) > 0.08) continue;
        float fade = 1.0;
        if (touch.z > 0.0) {
            // Dragged down and a little aside: its ridges run on as streaks.
            float past = min(d.y + 0.0050, 0.0);
            d.x += past * 0.30;
            d.y = max(d.y, -0.0050);
            fade = smoothstep(-touch.z, 0.0, past);
        }
        float c = cos(touch.x), s = sin(touch.x);
        float across = d.x * c + d.y * s, along = d.y * c - d.x * s;
        float far = length(vec2(across / finger.z, along / finger.w));
        far += (cloud(p / 0.0045, 4) - 0.5) * 0.45;
        float inside = 1.0 - smoothstep(0.72, 1.0, far);
        if (inside <= 0.0) continue;
        float bent = (lumps(p / 0.0085) - 0.5) * 0.0075;
        float loop = length(vec2(across * 1.30, (along + finger.w * 0.22) * 0.78));
        float wave = sin((loop + bent) * 2.0 * PI / RIDGE);
        // Too far to tell the ridges apart, they are an even smudge.
        float seen = 1.0 - smoothstep(0.35, 0.60, point / RIDGE);
        float ridges = mix(0.42, smoothstep(-0.25, 0.55, wave), seen);
        float pressed = mix(0.25, 1.0, smoothstep(0.34, 0.62, cloud(p / 0.013, 2)));
        float spots = mix(0.8, smoothstep(0.34, 0.46, cloud(p / 0.0016, 2)), seen);
        total = max(total, ridges * inside * pressed * spots * touch.y * fade * 0.26);
    }
    return total;
}

// A pane of the case.
vec4 pane(vec3 v, vec3 n, float blur, float back) {
    vec3 l;
    float far, shown;
    vec3 got = torch_light(at, noise_at(gl_FragCoord.xy), l, far, shown);
    // Dust takes light from either side and sends it to both.
    float point = max(length(dFdx(at)), length(dFdy(at)));
    vec2 on = abs(n.y) > 0.5 ? at.xz : abs(n.x) > 0.5 ? at.yz : at.xy;
    float sharp = 1.0 - smoothstep(2.5, 5.0, blur);
    float amount = 0.0140;
    if (sharp > 0.0) {
        // Each face of a pane has its own.
        on += dot(facing, vec3(1.0, 2.0, 3.0)) * 17.0;
        amount += sharp * 0.17 * max(specks(on, 0.0016, 0.20, point / 0.0016 * 0.6),
                                     specks(on, 0.0050, 0.13, point / 0.0050 * 0.6));
        // Blender has the prints on both faces: here, on one and twice as thick.
        if (abs(at.y + 0.318) < 0.002) amount += sharp * 0.60 * prints(at, point);
    }
    vec3 fell = got * abs(dot(n, l)) + NIGHT * 0.030;
    vec3 film = fell * vec3(0.62, 0.60, 0.57) * 0.5 / PI;
    vec3 reflected = around(at, reflect(-v, n), n, 0.02 + 0.2 * amount);
    return vec4(reflected * back * (1.0 - amount) + film * amount, 1.0 - (1.0 - back) * (1.0 - amount) * 0.975);
}

// A dark door, of one face: `surfaces.smoked_glass`.
vec4 door(vec3 v, vec3 n, float back) {
    float share = 0.11 + 0.8 * back / (2.0 - back);
    return vec4(around(at, reflect(-v, n), n, 0.06) * share, 1.0 - 0.62 * (1.0 - share));
}

// A valve, or anything else that is blown.
vec4 blown(vec3 v, vec3 n, float seen, float back) {
    vec3 l;
    float far, shown;
    vec3 got = torch_light(at + n * 0.0009, noise_at(gl_FragCoord.xy), l, far, shown) * shown;
    float edge = pow(1.0 - seen, 5.0) * 0.45, passed = (1.0 - back) * (1.0 - edge);
    float thin = 0.0, thick = 0.0;
    if ((shape.flags & 2u) != 0u) silvered(at, thin, thick);
    vec3 clear = vec3(0.0), mirror = vec3(0.0);
    if (thin < 1.0) clear = (around(at, reflect(-v, n), n, 0.02) + got * torch_shine(n, v, l, far, 0.02)) * back;
    if (thin > 0.0) {
        // Brown where it is thin, then silver.
        vec3 tone = mix(vec3(0.24, 0.14, 0.075), vec3(0.80, 0.775, 0.74), thick);
        float dull = 0.10 + 0.16 * (0.5 + 0.7 * (cloud(at / 0.004, 3) - 0.5));
        mirror = (around(at, reflect(-v, n), n, dull) + got * torch_shine(n, v, l, far, dull)) * tone;
    }
    return vec4(mix(clear, mirror, thin) + still, mix(1.0 - passed, mix(0.62, 1.0, thick), thin));
}

void main() {
    vec3 v = normalize(frame.eye.xyz - at), n = way_of(facing, v);
    bool flat_pane = (shape.flags & 32u) != 0u;
    // Its far face is counted in the near one.
    if (flat_pane && dot(n, v) < 0.0) discard;
    // Out of focus it is drawn before the lens blurs the picture; in focus,
    // after it (see `Drawing::panes`), and in between, some of each.
    float away = frame.lens.w / gl_FragCoord.z;
    float blur = abs(away - frame.lens.x) / away * frame.lens.y;
    float sharp = 1.0 - smoothstep(2.0, 6.0, blur);
    bool after = (shape.flags & 256u) != 0u;
    if (after ? sharp <= 0.0 : sharp >= 1.0) discard;

    if (dot(n, v) < 0.0) n = -n;
    float seen = clamp(dot(n, v), 0.0, 1.0);
    float back = two_faces(seen);
    if (flat_pane) light = pane(v, n, blur, back);
    else if ((shape.flags & 16u) != 0u) light = door(v, n, back);
    else light = blown(v, n, seen, back);
    // So that one over the other covers as much as the whole of it would.
    light *= after ? sharp : (1.0 - sharp) / (1.0 - sharp * light.a);
}
