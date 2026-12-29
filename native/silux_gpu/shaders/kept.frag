#version 460
#extension GL_GOOGLE_include_directive : require
#include "frame.glsl"

// What the panes reflect, kept from one picture to the next as the image behind the glass that
// it is. `glass.frag`, with `GLINTS`, casts a ray from one point of every four, now one and then
// another: here each point keeps what its own found and goes on with it, and only while it has
// none is it made up out of those round it. Without this, whatever is a point or two wide in a
// pane (a lamp, the slots of a grille) was there in one picture and not in the next.

layout(location = 0) out vec4 kept;  // how it will be seen; and how far it is, nought with no pane

layout(set = 0, binding = 56) uniform texture2D glints;
layout(set = 0, binding = 60) uniform texture2D glints_behind;
layout(set = 0, binding = 62) uniform texture2D kept_before;

// How much of a new ray counts where there is already something of its own; and of what those
// round it say, where its ray wasn't cast this time.
const float NEW = 0.25, OTHERS = 0.03;

// A cubic between the points of the picture before, that loses little each time (Keys, 1981).
vec3 of_past(vec2 uv, vec2 size) {
    const float KEEN = 0.65;
    vec2 at = uv * size, middle = floor(at - 0.5) + 0.5, f = at - middle, g = 1.0 - f;
    vec2 w0 = -KEEN * f * g * g, w3 = -KEEN * g * f * f;
    vec2 w1 = 1.0 + f * f * ((2.0 - KEEN) * f - (3.0 - KEEN)), w2 = 1.0 + g * g * ((2.0 - KEEN) * g - (3.0 - KEEN));
    vec2 w12 = w1 + w2, places[3] = vec2[]((middle - 1.0) / size, (middle + w2 / w12) / size, (middle + 2.0) / size);
    vec2 weights[3] = vec2[](w0, w12, w3);
    vec3 total = vec3(0.0);
    for (int x = 0; x < 3; x++)
        for (int y = 0; y < 3; y++)
            total += textureLod(sampler2D(kept_before, smooth_sampler), vec2(places[x].x, places[y].y), 0.0).rgb
                * weights[x].x * weights[y].y;
    return max(total, vec3(0.0));
}

void main() {
    kept = vec4(0.0);
    ivec2 last = textureSize(glints, 0) - 1;
    // Of those a ray was cast from, how far from here the nearest is: nought, it is this one.
    vec2 on = 0.5 * (gl_FragCoord.xy - 0.5 - vec2(turn_of_the_glints())), base = round(on);
    ivec2 mine = clamp(ivec2(base), ivec2(0), last);
    if (texelFetch(glints_behind, mine, 0).g <= 0.0) return;
    vec3 sum = vec3(0.0), least = vec3(1e9), most = vec3(0.0);
    // How far it is, by how much of each is seen: the edge of what shines goes with it.
    vec2 away = vec2(0.0);
    float weight = 0.0;
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++) {
            ivec2 there = clamp(mine + ivec2(x, y), ivec2(0), last);
            vec2 told = texelFetch(glints_behind, there, 0).rg;
            if (told.g <= 0.0) continue;
            vec3 c = texelFetch(glints, there, 0).rgb;
            vec2 off = base + vec2(x, y) - on;
            float w = exp(-2.2 * dot(off, off));
            sum += c * w;
            away += told * w;
            weight += w;
            least = min(least, c);
            most = max(most, c);
        }
    float far = away.x / max(away.y, 1e-6);
    vec3 round_it = sum / max(weight, 1e-6), own = texelFetch(glints, mine, 0).rgb;
    bool its_turn = distance(base, on) < 0.1;
    vec3 fresh = its_turn ? own : round_it;
    if (frame.look.y < 0.0) {
        // For its truth, the mean of all of its own.
        float many = -1.0 - frame.look.y;
        vec4 was = texelFetch(kept_before, ivec2(gl_FragCoord.xy), 0);
        float turns = floor(many / 4.0) + 1.0;
        kept = vec4(many < 4.0 || was.a <= 0.0 ? fresh : its_turn ? mix(was.rgb, own, 1.0 / turns) : was.rgb, far);
        return;
    }
    kept = vec4(round_it, far);
    if (frame.look.y < 0.5) return;
    vec2 size = vec2(textureSize(kept_before, 0)), uv = gl_FragCoord.xy / size;
    vec3 image = frame.eye.xyz + normalize(scene_at(uv, 0.1) - frame.eye.xyz) * far;
    vec4 now = frame.now * vec4(image, 1.0), was = frame.before * vec4(image, 1.0);
    vec2 there = uv + (was.xy / was.w - now.xy / now.w) * 0.5;
    if (was.w <= 0.0 || any(lessThan(there, vec2(0.0))) || any(greaterThan(there, vec2(1.0)))) return;
    // If it isn't the same image, it is of no use.
    float before = texelFetch(kept_before, ivec2(there * size), 0).a, then = distance(image, frame.eye.xyz - frame.went.xyz);
    if (before <= 0.0 || abs(before - then) > 0.25 * then + 0.10) return;
    // Something as narrow as a point may be in none of the rays of this picture, so what those round
    // it say is no reason to let it go. Its own is: more, the further that is from all there is.
    vec3 past = of_past(there, size), beyond = max(max(past - most, least - past), vec3(0.0));
    float other = smoothstep(0.04, 0.20, max(beyond.r, max(beyond.g, beyond.b)));
    kept.rgb = mix(past, fresh, its_turn ? mix(NEW, 0.6, other) : OTHERS);
}
